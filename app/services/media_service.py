"""FFprobe video inspection and Instagram Reel compliance validation."""
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.core.config import settings
from app.core.exceptions import MediaValidationError
from app.core.logging import logger

# Meta Reels limits: MP4/MOV, H.264/HEVC, AAC audio, max 1 GB, 3s to 15 min (900s)
MAX_REEL_SIZE_BYTES = 1024 * 1024 * 1024  # 1 GB
MIN_REEL_DURATION_SEC = 3.0
MAX_REEL_DURATION_SEC = 900.0
ALLOWED_VIDEO_CODECS = {"h264", "hevc", "h265"}


@dataclass
class VideoMetadata:
    filename: str
    size_bytes: int
    duration_seconds: Optional[float]
    width: Optional[int]
    height: Optional[int]
    video_codec: Optional[str]
    audio_codec: Optional[str]
    ffprobe_available: bool


class MediaInspectionService:
    """Validates local video files with FFprobe before R2 upload and IG container creation."""

    @staticmethod
    def is_ffprobe_available() -> bool:
        return shutil.which(settings.FFPROBE_PATH) is not None or Path(settings.FFPROBE_PATH).is_file()

    def inspect_video(self, file_path: Path, require_ffprobe: bool = True) -> VideoMetadata:
        path = Path(file_path)
        if not path.exists() or not path.is_file():
            raise MediaValidationError(f"Video file does not exist: {path}")

        size_bytes = path.stat().st_size
        if size_bytes == 0:
            raise MediaValidationError(f"Video file is empty (0 bytes): {path.name}")
        if size_bytes > MAX_REEL_SIZE_BYTES:
            raise MediaValidationError(
                f"Video {path.name} exceeds Meta's 1 GB Reels size limit ({round(size_bytes / (1024**3), 2)} GB)."
            )

        if not self.is_ffprobe_available():
            if require_ffprobe:
                raise MediaValidationError(
                    "FFprobe binary not found. Install FFmpeg/FFprobe and ensure it is on PATH or set FFPROBE_PATH in .env."
                )
            logger.warning(f"FFprobe not installed; skipping codec/duration inspection for {path.name}")
            return VideoMetadata(
                filename=path.name,
                size_bytes=size_bytes,
                duration_seconds=None,
                width=None,
                height=None,
                video_codec=None,
                audio_codec=None,
                ffprobe_available=False,
            )

        cmd = [
            settings.FFPROBE_PATH,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            raise MediaValidationError(f"Failed to execute FFprobe on {path.name}: {exc}") from exc

        if proc.returncode != 0 or not proc.stdout.strip():
            raise MediaValidationError(f"FFprobe could not parse video file {path.name}. File may be corrupt.")

        try:
            probe = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise MediaValidationError(f"Invalid FFprobe JSON output for {path.name}: {exc}") from exc

        streams = probe.get("streams", [])
        fmt = probe.get("format", {})
        video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
        audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

        if not video_stream:
            raise MediaValidationError(f"No video stream found in {path.name}.")

        video_codec = (video_stream.get("codec_name") or "").lower()
        if video_codec and video_codec not in ALLOWED_VIDEO_CODECS:
            raise MediaValidationError(
                f"Unsupported video codec '{video_codec}' in {path.name}. Meta Reels require H.264 or HEVC."
            )

        duration_raw = fmt.get("duration") or video_stream.get("duration")
        duration_sec = float(duration_raw) if duration_raw is not None else None
        if duration_sec is not None:
            if duration_sec < MIN_REEL_DURATION_SEC:
                raise MediaValidationError(
                    f"Video {path.name} is too short ({duration_sec:.1f}s). Reels must be at least {MIN_REEL_DURATION_SEC}s."
                )
            if duration_sec > MAX_REEL_DURATION_SEC:
                raise MediaValidationError(
                    f"Video {path.name} exceeds maximum 15-minute Reel duration ({duration_sec:.1f}s)."
                )

        return VideoMetadata(
            filename=path.name,
            size_bytes=size_bytes,
            duration_seconds=duration_sec,
            width=int(video_stream["width"]) if video_stream.get("width") else None,
            height=int(video_stream["height"]) if video_stream.get("height") else None,
            video_codec=video_codec or None,
            audio_codec=(audio_stream.get("codec_name") or "").lower() if audio_stream else None,
            ffprobe_available=True,
        )
