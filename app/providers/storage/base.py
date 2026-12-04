"""Abstract interface for temporary public media storage providers."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class StorageUploadResult:
    object_key: str
    public_url: str
    size_bytes: int
    etag: Optional[str] = None


@dataclass
class StorageObjectStatus:
    exists: bool
    object_key: str
    size_bytes: int = 0
    etag: Optional[str] = None
    last_modified: Optional[str] = None


class MediaStorageProvider(ABC):
    """Contract for temporary cloud media hosting required by Meta's video_url fetch."""

    provider_name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if all required provider credentials/settings are present."""

    @abstractmethod
    def upload(
        self,
        local_path: Path,
        object_key: str,
        content_type: str = "video/mp4",
    ) -> StorageUploadResult:
        """Upload a local file to temporary storage and verify existence."""

    @abstractmethod
    def get_public_url(self, object_key: str) -> str:
        """Return a publicly accessible HTTPS URL Meta's servers can fetch."""

    @abstractmethod
    def delete(self, object_key: str) -> bool:
        """Delete a temporary object from storage."""

    @abstractmethod
    def check_status(self, object_key: str) -> StorageObjectStatus:
        """Verify whether the object exists in storage and return metadata."""

    @abstractmethod
    def list_objects(self, prefix: str = "") -> List[Dict]:
        """List existing temporary objects for orphan detection and monitoring."""
