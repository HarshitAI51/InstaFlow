"""Local Windows/POSIX filesystem video source provider."""
from pathlib import Path
from typing import List
from app.core.exceptions import VideoNotFoundError
from app.providers.video_sources.base import VideoSourceItem, VideoSourceProvider

SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v"}


class LocalVideoProvider(VideoSourceProvider):
    """Reads and validates local video files without modifying or moving originals."""

    source_type = "local"

    def list_videos(self, location_ref: str) -> List[VideoSourceItem]:
        folder = Path(location_ref)
        if not folder.exists() or not folder.is_dir():
            raise VideoNotFoundError(f"Directory does not exist: {location_ref}")

        items: List[VideoSourceItem] = []
        for entry in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_file() and entry.suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS:
                stat = entry.stat()
                items.append(
                    VideoSourceItem(
                        filename=entry.name,
                        source=self.source_type,
                        source_reference=str(entry.resolve()),
                        size_bytes=stat.st_size,
                        extension=entry.suffix.lower(),
                    )
                )
        return items

    def get_video(self, source_reference: str) -> Path:
        path = Path(source_reference)
        if not path.exists() or not path.is_file():
            raise VideoNotFoundError(f"Local video file missing: {source_reference}")
        return path.resolve()

    def validate_video(self, source_reference: str) -> bool:
        path = Path(source_reference)
        return (
            path.exists()
            and path.is_file()
            and path.suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS
            and path.stat().st_size > 0
        )
