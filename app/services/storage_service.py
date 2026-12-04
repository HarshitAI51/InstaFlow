"""Temporary storage lifecycle, retention tracking, and orphan cleanup service."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import StorageError
from app.core.logging import logger
from app.database.models import (
    JobStatus,
    PublishingLog,
    StorageCleanupStatus,
    TemporaryStorageObject,
    VideoJob,
)
from app.providers.storage.base import MediaStorageProvider, StorageUploadResult
from app.providers.storage.cloudflare_r2 import CloudflareR2Provider, build_unique_r2_key


class TemporaryStorageService:
    """Manages temporary R2 uploads, retention windows, and orphan cleanup."""

    def __init__(self, provider: Optional[MediaStorageProvider] = None):
        self.provider: MediaStorageProvider = provider or CloudflareR2Provider()

    def upload_for_job(self, db: Session, job: VideoJob, local_path: Path) -> StorageUploadResult:
        """Upload one scheduled video just before publishing and track it in SQLite."""
        account_id = job.account_id or 0
        object_key = build_unique_r2_key(account_id=account_id, job_id=job.id, filename=job.filename)
        result = self.provider.upload(local_path=local_path, object_key=object_key)

        record = TemporaryStorageObject(
            account_id=job.account_id,
            video_job_id=job.id,
            provider=self.provider.provider_name,
            object_key=result.object_key,
            public_url=result.public_url,
            size_bytes=result.size_bytes,
            cleanup_status=StorageCleanupStatus.ACTIVE.value,
        )
        job.r2_object_key = result.object_key
        db.add(record)
        db.add(
            PublishingLog(
                account_id=job.account_id,
                video_job_id=job.id,
                action="R2_UPLOAD",
                result="SUCCESS",
                error_message=None,
            )
        )
        db.commit()
        return result

    def mark_for_retention(self, db: Session, object_key: str, reason: str, hours: int) -> None:
        """Retain a temporary R2 object for configured hours when a job fails or is uncertain."""
        record = (
            db.query(TemporaryStorageObject)
            .filter(TemporaryStorageObject.object_key == object_key)
            .first()
        )
        if not record:
            return
        record.cleanup_status = StorageCleanupStatus.PENDING_CLEANUP.value
        record.retain_until = datetime.now(timezone.utc) + timedelta(hours=hours)
        record.last_error = reason
        db.commit()

    def cleanup_object(self, db: Session, object_key: str, reason: str = "Published cleanup") -> bool:
        """Delete temporary object from R2 and update its DB lifecycle status."""
        if not object_key:
            return True
        record = (
            db.query(TemporaryStorageObject)
            .filter(TemporaryStorageObject.object_key == object_key)
            .first()
        )
        try:
            self.provider.delete(object_key)
            now = datetime.now(timezone.utc)
            if record:
                record.cleanup_status = StorageCleanupStatus.CLEANED.value
                record.cleaned_at = now
                record.last_error = None
                db.add(
                    PublishingLog(
                        account_id=record.account_id,
                        video_job_id=record.video_job_id,
                        action="R2_CLEANUP",
                        result="SUCCESS",
                        error_message=reason,
                    )
                )
            db.commit()
            return True
        except StorageError as exc:
            if record:
                record.cleanup_status = StorageCleanupStatus.CLEANUP_FAILED.value
                record.cleanup_attempts += 1
                record.last_error = str(exc)
                db.add(
                    PublishingLog(
                        account_id=record.account_id,
                        video_job_id=record.video_job_id,
                        action="R2_CLEANUP",
                        result="FAILED",
                        error_message=str(exc),
                    )
                )
                db.commit()
            logger.error(f"Temporary R2 cleanup failed for {object_key}: {exc}")
            return False

    def run_orphan_cleanup(self, db: Session) -> Dict[str, int]:
        """
        Clean up expired temporary objects and orphaned R2 objects whose jobs are already
        PUBLISHED/CANCELLED or past retention deadlines.
        """
        stats = {"cleaned": 0, "failed": 0, "skipped": 0}
        if not self.provider.is_configured():
            return stats

        now = datetime.now(timezone.utc)
        candidates = (
            db.query(TemporaryStorageObject)
            .filter(
                TemporaryStorageObject.cleanup_status.in_(
                    [
                        StorageCleanupStatus.ACTIVE.value,
                        StorageCleanupStatus.PENDING_CLEANUP.value,
                        StorageCleanupStatus.CLEANUP_FAILED.value,
                    ]
                )
            )
            .all()
        )

        for obj in candidates:
            should_clean = False
            job = db.query(VideoJob).filter(VideoJob.id == obj.video_job_id).first() if obj.video_job_id else None

            if job is None:
                # Orphaned record with no parent job
                should_clean = True
            elif job.status in (JobStatus.PUBLISHED.value, JobStatus.CANCELLED.value):
                should_clean = True
            elif obj.retain_until is not None:
                retain_dt = obj.retain_until
                if retain_dt.tzinfo is None:
                    retain_dt = retain_dt.replace(tzinfo=timezone.utc)
                if now >= retain_dt:
                    should_clean = True
            elif job.status in (JobStatus.FAILED.value, JobStatus.UNCERTAIN.value):
                # Enforce retention period if retain_until wasn't set
                hours = (
                    settings.R2_UNCERTAIN_RETENTION_HOURS
                    if job.status == JobStatus.UNCERTAIN.value
                    else settings.R2_FAILED_RETENTION_HOURS
                )
                uploaded_dt = obj.uploaded_at
                if uploaded_dt.tzinfo is None:
                    uploaded_dt = uploaded_dt.replace(tzinfo=timezone.utc)
                if now >= uploaded_dt + timedelta(hours=hours):
                    should_clean = True

            if not should_clean:
                stats["skipped"] += 1
                continue

            if self.cleanup_object(db, obj.object_key, reason="Automated retention/orphan cleanup"):
                stats["cleaned"] += 1
            else:
                stats["failed"] += 1

        return stats

    def get_monitoring_summary(self, db: Session) -> Dict:
        """Return R2 configuration and temporary object tracking stats for the UI."""
        active_objs = (
            db.query(TemporaryStorageObject)
            .filter(TemporaryStorageObject.cleanup_status == StorageCleanupStatus.ACTIVE.value)
            .all()
        )
        pending_objs = (
            db.query(TemporaryStorageObject)
            .filter(TemporaryStorageObject.cleanup_status == StorageCleanupStatus.PENDING_CLEANUP.value)
            .all()
        )
        failed_objs = (
            db.query(TemporaryStorageObject)
            .filter(TemporaryStorageObject.cleanup_status == StorageCleanupStatus.CLEANUP_FAILED.value)
            .all()
        )
        cleaned_count = (
            db.query(TemporaryStorageObject)
            .filter(TemporaryStorageObject.cleanup_status == StorageCleanupStatus.CLEANED.value)
            .count()
        )

        total_bytes = sum(o.size_bytes for o in (active_objs + pending_objs + failed_objs))

        return {
            "provider": self.provider.provider_name,
            "configured": self.provider.is_configured(),
            "bucket_name": settings.CLOUDFLARE_BUCKET_NAME or None,
            "public_base_url_configured": bool(settings.CLOUDFLARE_PUBLIC_BASE_URL),
            "active_objects_count": len(active_objs),
            "pending_cleanup_count": len(pending_objs),
            "failed_cleanup_count": len(failed_objs),
            "cleaned_total_count": cleaned_count,
            "total_temporary_bytes": total_bytes,
            "total_temporary_mb": round(total_bytes / (1024 * 1024), 2),
            "failed_retention_hours": settings.R2_FAILED_RETENTION_HOURS,
            "uncertain_retention_hours": settings.R2_UNCERTAIN_RETENTION_HOURS,
            "failed_cleanup_warnings": [
                {
                    "id": o.id,
                    "object_key": o.object_key,
                    "video_job_id": o.video_job_id,
                    "cleanup_attempts": o.cleanup_attempts,
                    "last_error": o.last_error,
                }
                for o in failed_objs[:10]
            ],
        }
