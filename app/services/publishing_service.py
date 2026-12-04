"""End-to-end single-job publishing pipeline: Local -> FFprobe -> R2 -> Meta IG -> Cleanup."""
from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import (
    InstagramAuthError,
    InstagramPublishError,
    MediaValidationError,
    StorageError,
    VideoNotFoundError,
)
from app.core.logging import logger
from app.core.security import decrypt_token, encrypt_token
from app.database.models import (
    AccountConnectionStatus,
    InstagramAccount,
    JobStatus,
    PublishingLog,
    VideoJob,
)
from app.providers.instagram.client import InstagramGraphClient
from app.providers.instagram.publisher import InstagramPublisher
from app.providers.video_sources.local import LocalVideoProvider
from app.services.media_service import MediaInspectionService
from app.services.queue_service import get_or_create_account_setting
from app.services.storage_service import TemporaryStorageService


class PublishingService:
    """Executes idempotent, account-isolated Reel publishing with R2 temporary hosting."""

    def __init__(
        self,
        storage_service: Optional[TemporaryStorageService] = None,
        ig_client: Optional[InstagramGraphClient] = None,
        media_service: Optional[MediaInspectionService] = None,
        local_provider: Optional[LocalVideoProvider] = None,
    ):
        self.storage_service = storage_service or TemporaryStorageService()
        self.ig_client = ig_client or InstagramGraphClient()
        self.ig_publisher = InstagramPublisher(self.ig_client)
        self.media_service = media_service or MediaInspectionService()
        self.local_provider = local_provider or LocalVideoProvider()

    @staticmethod
    def _compose_caption(caption: str, hashtags: Optional[str]) -> str:
        text = (caption or "").strip()
        tags = (hashtags or "").strip()
        if tags:
            return f"{text}\n\n{tags}".strip()
        return text

    def _get_valid_access_token(self, db: Session, account: InstagramAccount) -> str:
        """Decrypt token, detect expiry, and proactively refresh Instagram Login tokens."""
        if account.connection_status != AccountConnectionStatus.CONNECTED.value:
            raise InstagramAuthError(f"Account '{account.account_name}' is {account.connection_status}.")
        if not account.token_reference:
            account.connection_status = AccountConnectionStatus.DISCONNECTED.value
            db.commit()
            raise InstagramAuthError(f"Account '{account.account_name}' has no stored access token.")

        now = datetime.now(timezone.utc)
        if account.token_expiry:
            expiry = account.token_expiry
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if expiry <= now:
                account.connection_status = AccountConnectionStatus.EXPIRED.value
                account.last_error = "OAuth token expired. Please reconnect account."
                db.commit()
                raise InstagramAuthError(account.last_error)

        token = decrypt_token(account.token_reference)

        # Refresh Instagram Login token if within 7 days of expiry
        if account.auth_provider == "instagram" and account.token_expiry:
            expiry = account.token_expiry
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if expiry - now <= timedelta(days=7):
                try:
                    refreshed = self.ig_client.refresh_instagram_token(token)
                    token = refreshed["access_token"]
                    account.token_reference = encrypt_token(token)
                    account.token_expiry = refreshed["token_expiry"]
                    db.add(
                        PublishingLog(
                            account_id=account.id,
                            action="TOKEN_REFRESH",
                            result="SUCCESS",
                        )
                    )
                    db.commit()
                except InstagramAuthError as exc:
                    logger.warning(f"Token refresh failed for account {account.id}: {exc}")

        return token

    def execute_job(self, db: Session, job: VideoJob, require_ffprobe: bool = False) -> VideoJob:
        """
        Run full publishing lifecycle for a claimed VideoJob.
        Never deletes local original file; deletes R2 object after verified publish.
        """
        account = db.query(InstagramAccount).filter(InstagramAccount.id == job.account_id).first()
        if not account:
            job.status = JobStatus.FAILED.value
            job.last_error = "Target Instagram account not found."
            job.locked_by = None
            job.locked_at = None
            db.commit()
            return job

        account_setting = get_or_create_account_setting(db, account.id)
        uploaded_key: Optional[str] = job.r2_object_key

        try:
            # 1. Authenticate & inspect token
            access_token = self._get_valid_access_token(db, account)

            # 2. Read local file (never moved/deleted)
            if not job.source_reference:
                raise VideoNotFoundError(job.filename)
            local_path = self.local_provider.get_video(job.source_reference)

            # 3. Validate with FFprobe (graceful when binary missing if require_ffprobe=False)
            self.media_service.inspect_video(local_path, require_ffprobe=require_ffprobe)

            # 4. Upload ONLY this job's video to Cloudflare R2
            job.status = JobStatus.UPLOADING.value
            db.commit()
            upload_res = self.storage_service.upload_for_job(db, job, local_path)
            uploaded_key = upload_res.object_key

            # 5. Create Instagram Reel container
            job.status = JobStatus.PROCESSING.value
            db.commit()
            full_caption = self._compose_caption(job.caption, job.hashtags)
            container_id = self.ig_client.create_reel_container(
                ig_user_id=account.instagram_user_id,
                access_token=access_token,
                video_url=upload_res.public_url,
                caption=full_caption,
                auth_provider=account.auth_provider,
            )
            job.instagram_container_id = container_id
            db.commit()

            # 6. Wait for Meta container processing
            self.ig_publisher.wait_for_container_ready(
                container_id=container_id,
                access_token=access_token,
                auth_provider=account.auth_provider,
            )
            job.status = JobStatus.READY.value
            db.commit()

            # 7. Publish the Reel
            job.status = JobStatus.PUBLISHING.value
            db.commit()
            media_id = self.ig_client.publish_container(
                ig_user_id=account.instagram_user_id,
                container_id=container_id,
                access_token=access_token,
                auth_provider=account.auth_provider,
            )

            # 8. Verify successful publishing
            self.ig_client.verify_media_exists(
                media_id=media_id,
                access_token=access_token,
                auth_provider=account.auth_provider,
            )

            job.instagram_media_id = media_id
            job.status = JobStatus.PUBLISHED.value
            job.published_at = datetime.now(timezone.utc)
            job.last_error = None
            job.locked_by = None
            job.locked_at = None
            db.add(
                PublishingLog(
                    account_id=account.id,
                    video_job_id=job.id,
                    action="REEL_PUBLISH",
                    result="SUCCESS",
                    error_message=f"Published IG media_id={media_id}",
                )
            )
            db.commit()

            # 9. Clean up temporary R2 object only after verified publish
            if uploaded_key:
                self.storage_service.cleanup_object(
                    db,
                    uploaded_key,
                    reason=f"Verified publish media_id={media_id}",
                )
            return job

        except InstagramAuthError as exc:
            # Mark ONLY this account as needing re-auth; other accounts keep running
            account.connection_status = AccountConnectionStatus.EXPIRED.value
            account.last_error = str(exc)
            job.status = JobStatus.FAILED.value
            job.last_error = str(exc)
            job.locked_by = None
            job.locked_at = None
            db.add(
                PublishingLog(
                    account_id=account.id,
                    video_job_id=job.id,
                    action="REEL_PUBLISH",
                    result="AUTH_ERROR",
                    error_message=str(exc),
                )
            )
            db.commit()
            if uploaded_key:
                self.storage_service.mark_for_retention(
                    db, uploaded_key, reason=str(exc), hours=settings.R2_FAILED_RETENTION_HOURS
                )
            return job

        except InstagramPublishError as exc:
            if exc.uncertain:
                # Never blind-retry uncertain results
                job.status = JobStatus.UNCERTAIN.value
                job.last_error = str(exc)
                job.locked_by = None
                job.locked_at = None
                db.add(
                    PublishingLog(
                        account_id=account.id,
                        video_job_id=job.id,
                        action="REEL_PUBLISH",
                        result="UNCERTAIN",
                        error_message=str(exc),
                    )
                )
                db.commit()
                if uploaded_key:
                    self.storage_service.mark_for_retention(
                        db, uploaded_key, reason=str(exc), hours=settings.R2_UNCERTAIN_RETENTION_HOURS
                    )
                return job

            self._handle_retryable_failure(db, job, account_setting.retry_limit, str(exc), uploaded_key)
            return job

        except (StorageError, VideoNotFoundError, MediaValidationError, Exception) as exc:
            logger.error(f"Publishing error for job {job.id} (account {account.id}): {exc}")
            retryable = isinstance(exc, StorageError)
            if retryable:
                self._handle_retryable_failure(db, job, account_setting.retry_limit, str(exc), uploaded_key)
            else:
                job.status = JobStatus.FAILED.value
                job.last_error = str(exc)
                job.locked_by = None
                job.locked_at = None
                db.add(
                    PublishingLog(
                        account_id=account.id,
                        video_job_id=job.id,
                        action="REEL_PUBLISH",
                        result="FAILED",
                        error_message=str(exc),
                    )
                )
                db.commit()
                if uploaded_key:
                    self.storage_service.mark_for_retention(
                        db, uploaded_key, reason=str(exc), hours=settings.R2_FAILED_RETENTION_HOURS
                    )
            return job

    def _handle_retryable_failure(
        self,
        db: Session,
        job: VideoJob,
        retry_limit: int,
        error_msg: str,
        uploaded_key: Optional[str],
    ) -> None:
        job.retry_count += 1
        job.locked_by = None
        job.locked_at = None
        job.last_error = error_msg

        if job.retry_count <= retry_limit:
            # Schedule retry 10 minutes out without blocking other accounts
            job.status = JobStatus.PENDING.value
            job.scheduled_at = datetime.now(timezone.utc) + timedelta(minutes=10)
            result_label = f"RETRY_SCHEDULED ({job.retry_count}/{retry_limit})"
        else:
            job.status = JobStatus.FAILED.value
            result_label = "FAILED_MAX_RETRIES"

        db.add(
            PublishingLog(
                account_id=job.account_id,
                video_job_id=job.id,
                action="REEL_PUBLISH",
                result=result_label,
                error_message=error_msg,
            )
        )
        db.commit()
        if uploaded_key:
            self.storage_service.mark_for_retention(
                db, uploaded_key, reason=error_msg, hours=settings.R2_FAILED_RETENTION_HOURS
            )

    def verify_uncertain_job(self, db: Session, job: VideoJob) -> VideoJob:
        """
        Inspect saved Meta container status for an UNCERTAIN job before allowing retry,
        preventing duplicate Reel posts.
        """
        if job.status != JobStatus.UNCERTAIN.value:
            return job

        account = db.query(InstagramAccount).filter(InstagramAccount.id == job.account_id).first()
        if not account:
            raise InstagramAuthError("Associated Instagram account not found.")

        if not job.instagram_container_id:
            # Failed before a container was ever recorded; safe to reset to PENDING
            job.status = JobStatus.PENDING.value
            job.last_error = "Verified: no Meta container created. Safe to retry."
            db.commit()
            return job

        token = self._get_valid_access_token(db, account)
        status_data = self.ig_client.get_container_status(
            container_id=job.instagram_container_id,
            access_token=token,
            auth_provider=account.auth_provider,
        )
        code = (status_data.get("status_code") or "").upper()

        if code == "PUBLISHED":
            job.status = JobStatus.PUBLISHED.value
            job.published_at = datetime.now(timezone.utc)
            job.last_error = None
            db.add(
                PublishingLog(
                    account_id=account.id,
                    video_job_id=job.id,
                    action="UNCERTAIN_VERIFY",
                    result="CONFIRMED_PUBLISHED",
                    error_message="Meta container already PUBLISHED; avoided duplicate post.",
                )
            )
            db.commit()
            if job.r2_object_key:
                self.storage_service.cleanup_object(db, job.r2_object_key, reason="Verified already published")
        elif code in ("ERROR", "EXPIRED"):
            job.status = JobStatus.FAILED.value
            job.last_error = f"Container status {code}: safe to retry."
            db.commit()
        elif code == "FINISHED":
            # Container processed and ready to publish without re-uploading!
            media_id = self.ig_client.publish_container(
                ig_user_id=account.instagram_user_id,
                container_id=job.instagram_container_id,
                access_token=token,
                auth_provider=account.auth_provider,
            )
            job.instagram_media_id = media_id
            job.status = JobStatus.PUBLISHED.value
            job.published_at = datetime.now(timezone.utc)
            job.last_error = None
            db.commit()
            if job.r2_object_key:
                self.storage_service.cleanup_object(db, job.r2_object_key, reason="Published after verification")

        return job
