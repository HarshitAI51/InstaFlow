"""Cloudflare R2 S3-compatible temporary media storage adapter."""
import mimetypes
import re
import uuid
from pathlib import Path
from typing import Dict, List, Optional
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings
from app.core.exceptions import StorageError
from app.core.logging import logger
from app.providers.storage.base import (
    MediaStorageProvider,
    StorageObjectStatus,
    StorageUploadResult,
)


def _sanitize_filename(filename: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", filename).strip("_")
    return cleaned or "reel.mp4"


def build_unique_r2_key(account_id: int, job_id: int, filename: str) -> str:
    """Generate a collision-free object key per publishing attempt."""
    attempt_id = uuid.uuid4().hex[:12]
    safe_name = _sanitize_filename(filename)
    prefix = settings.R2_TEMP_PREFIX.strip("/")
    return f"{prefix}/acc-{account_id}/job-{job_id}/{attempt_id}_{safe_name}"


class CloudflareR2Provider(MediaStorageProvider):
    """Temporary Cloudflare R2 storage using boto3 S3-compatible API."""

    provider_name = "cloudflare_r2"

    def __init__(
        self,
        account_id: Optional[str] = None,
        access_key_id: Optional[str] = None,
        secret_access_key: Optional[str] = None,
        bucket_name: Optional[str] = None,
        public_base_url: Optional[str] = None,
    ):
        self.account_id = (account_id if account_id is not None else settings.CLOUDFLARE_ACCOUNT_ID).strip()
        self.access_key_id = (access_key_id if access_key_id is not None else settings.CLOUDFLARE_ACCESS_KEY_ID).strip()
        self.secret_access_key = (
            secret_access_key if secret_access_key is not None else settings.CLOUDFLARE_SECRET_ACCESS_KEY
        ).strip()
        self.bucket_name = (bucket_name if bucket_name is not None else settings.CLOUDFLARE_BUCKET_NAME).strip()
        self.public_base_url = (
            public_base_url if public_base_url is not None else settings.CLOUDFLARE_PUBLIC_BASE_URL
        ).strip().rstrip("/")
        self._client = None

    def is_configured(self) -> bool:
        return bool(
            self.account_id
            and self.access_key_id
            and self.secret_access_key
            and self.bucket_name
            and self.public_base_url
        )

    def _ensure_configured(self) -> None:
        if not self.is_configured():
            raise StorageError(
                "Cloudflare R2 is not fully configured. Set CLOUDFLARE_ACCOUNT_ID, "
                "CLOUDFLARE_ACCESS_KEY_ID, CLOUDFLARE_SECRET_ACCESS_KEY, "
                "CLOUDFLARE_BUCKET_NAME, and CLOUDFLARE_PUBLIC_BASE_URL in .env."
            )

    def _get_client(self):
        self._ensure_configured()
        if self._client is None:
            endpoint_url = f"https://{self.account_id}.r2.cloudflarestorage.com"
            self._client = boto3.client(
                "s3",
                endpoint_url=endpoint_url,
                aws_access_key_id=self.access_key_id,
                aws_secret_access_key=self.secret_access_key,
                region_name="auto",
                config=Config(
                    signature_version="s3v4",
                    retries={"max_attempts": 3, "mode": "standard"},
                    connect_timeout=15,
                    read_timeout=120,
                ),
            )
        return self._client

    def get_public_url(self, object_key: str) -> str:
        """
        Build a public HTTPS URL Meta's Graph API servers can fetch directly.
        Uses CLOUDFLARE_PUBLIC_BASE_URL (recommended: custom domain or R2.dev public access
        with directory listing disabled so only exact unguessable object keys are reachable).
        """
        self._ensure_configured()
        key = object_key.lstrip("/")
        if not self.public_base_url.startswith(("https://", "http://")):
            raise StorageError("CLOUDFLARE_PUBLIC_BASE_URL must start with https://")
        return f"{self.public_base_url}/{key}"

    def upload(
        self,
        local_path: Path,
        object_key: str,
        content_type: Optional[str] = None,
    ) -> StorageUploadResult:
        self._ensure_configured()
        path = Path(local_path)
        if not path.exists() or not path.is_file():
            raise StorageError(f"Local video file does not exist for upload: {path}")

        guessed_type, _ = mimetypes.guess_type(path.name)
        resolved_type = content_type or guessed_type or "video/mp4"
        file_size = path.stat().st_size

        client = self._get_client()
        try:
            logger.info(f"Uploading {path.name} ({file_size} bytes) to Cloudflare R2 key={object_key}")
            client.upload_file(
                Filename=str(path),
                Bucket=self.bucket_name,
                Key=object_key,
                ExtraArgs={"ContentType": resolved_type},
            )
            status = self.check_status(object_key)
            if not status.exists:
                raise StorageError(f"R2 upload verification failed: object {object_key} not found after upload.")
            if status.size_bytes and status.size_bytes != file_size:
                raise StorageError(
                    f"R2 upload size mismatch for {object_key}: expected {file_size}, got {status.size_bytes}"
                )
            public_url = self.get_public_url(object_key)
            return StorageUploadResult(
                object_key=object_key,
                public_url=public_url,
                size_bytes=file_size,
                etag=status.etag,
            )
        except StorageError:
            raise
        except (BotoCoreError, ClientError, OSError) as exc:
            logger.error(f"Cloudflare R2 upload error for {object_key}: {exc}")
            raise StorageError(f"R2 upload failed: {exc}") from exc

    def check_status(self, object_key: str) -> StorageObjectStatus:
        self._ensure_configured()
        client = self._get_client()
        try:
            resp = client.head_object(Bucket=self.bucket_name, Key=object_key)
            return StorageObjectStatus(
                exists=True,
                object_key=object_key,
                size_bytes=int(resp.get("ContentLength", 0)),
                etag=resp.get("ETag", "").strip('"'),
                last_modified=resp["LastModified"].isoformat() if resp.get("LastModified") else None,
            )
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in ("404", "NoSuchKey", "NotFound"):
                return StorageObjectStatus(exists=False, object_key=object_key)
            raise StorageError(f"R2 head_object error for {object_key}: {exc}") from exc
        except BotoCoreError as exc:
            raise StorageError(f"R2 connection error during status check: {exc}") from exc

    def delete(self, object_key: str) -> bool:
        self._ensure_configured()
        client = self._get_client()
        try:
            client.delete_object(Bucket=self.bucket_name, Key=object_key)
            logger.info(f"Deleted temporary R2 object: {object_key}")
            return True
        except (BotoCoreError, ClientError) as exc:
            logger.error(f"Failed to delete R2 object {object_key}: {exc}")
            raise StorageError(f"R2 delete failed for {object_key}: {exc}") from exc

    def list_objects(self, prefix: str = "") -> List[Dict]:
        self._ensure_configured()
        client = self._get_client()
        effective_prefix = prefix or settings.R2_TEMP_PREFIX.strip("/")
        objects: List[Dict] = []
        try:
            paginator = client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self.bucket_name, Prefix=effective_prefix):
                for item in page.get("Contents", []):
                    objects.append(
                        {
                            "object_key": item["Key"],
                            "size_bytes": int(item.get("Size", 0)),
                            "last_modified": item["LastModified"].isoformat() if item.get("LastModified") else None,
                            "etag": item.get("ETag", "").strip('"'),
                        }
                    )
            return objects
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"Failed to list R2 objects: {exc}") from exc
