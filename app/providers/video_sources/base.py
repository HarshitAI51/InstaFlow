"""Abstract interface for video source providers (Local, Google Drive, etc.)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class VideoSourceItem:
    filename: str
    source: str
    source_reference: str
    size_bytes: int
    extension: str


class VideoSourceProvider(ABC):
    """Common contract so queue & publishing do not depend on storage location."""

    source_type: str = "base"

    @abstractmethod
    def list_videos(self, location_ref: str) -> List[VideoSourceItem]:
        """List available video files in the given folder or remote container."""

    @abstractmethod
    def get_video(self, source_reference: str) -> Path:
        """Resolve or stage a local Path ready for FFprobe and temporary upload."""

    @abstractmethod
    def validate_video(self, source_reference: str) -> bool:
        """Check that the video exists and has a supported extension."""
