"""Multi-account video library, local folder scanner, and FFprobe inspection endpoints."""
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.core.logging import logger
from app.database.models import InstagramAccount, JobStatus, VideoJob
from app.providers.video_sources.local import LocalVideoProvider
from app.services.media_service import MediaInspectionService

router = APIRouter(prefix="/videos", tags=["Videos"])


class VideoUpdateSchema(BaseModel):
    caption: Optional[str] = None
    hashtags: Optional[str] = None
    scheduled_at: Optional[str] = None


class FolderScanRequest(BaseModel):
    folder_path: str


class FileInspectRequest(BaseModel):
    file_path: str


@router.get("")
def list_videos(
    account_id: Optional[int] = Query(None, description="Filter by Instagram account ID"),
    status: Optional[str] = Query(None, description="Filter by status: PENDING, PUBLISHED, etc."),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """List video jobs across accounts or for a specific account."""
    query = db.query(VideoJob)
    if account_id is not None:
        query = query.filter(VideoJob.account_id == account_id)
    if status:
        query = query.filter(VideoJob.status == status.upper())

    total = query.count()
    items = query.order_by(VideoJob.created_at.desc()).offset(offset).limit(limit).all()
    accounts = {a.id: a.account_name for a in db.query(InstagramAccount).all()}

    return {
        "total": total,
        "items": [
            {
                "id": v.id,
                "account_id": v.account_id,
                "account_name": accounts.get(v.account_id),
                "batch_id": v.batch_id,
                "filename": v.filename,
                "source": v.source,
                "source_reference": v.source_reference,
                "caption": v.caption,
                "hashtags": v.hashtags,
                "sequence_number": v.sequence_number,
                "scheduled_at": v.scheduled_at.isoformat() if v.scheduled_at else None,
                "status": v.status,
                "retry_count": v.retry_count,
                "r2_object_key": v.r2_object_key,
                "instagram_container_id": v.instagram_container_id,
                "instagram_media_id": v.instagram_media_id,
                "last_error": v.last_error,
                "published_at": v.published_at.isoformat() if v.published_at else None,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in items
        ],
    }


@router.post("/scan")
def scan_folder(payload: FolderScanRequest):
    """Scan a local directory for compatible video files without moving originals."""
    provider = LocalVideoProvider()
    videos = provider.list_videos(payload.folder_path)
    ffprobe_ready = MediaInspectionService.is_ffprobe_available()

    return {
        "folder_path": str(Path(payload.folder_path).resolve()),
        "total_found": len(videos),
        "ffprobe_available": ffprobe_ready,
        "videos": [
            {
                "filename": v.filename,
                "absolute_path": v.source_reference,
                "size_bytes": v.size_bytes,
                "size_mb": round(v.size_bytes / (1024 * 1024), 2),
                "extension": v.extension,
            }
            for v in videos
        ],
    }


@router.post("/inspect")
def inspect_local_video(payload: FileInspectRequest):
    """Validate a single local video file with FFprobe."""
    meta = MediaInspectionService().inspect_video(Path(payload.file_path), require_ffprobe=False)
    return {
        "filename": meta.filename,
        "size_bytes": meta.size_bytes,
        "size_mb": round(meta.size_bytes / (1024 * 1024), 2),
        "duration_seconds": meta.duration_seconds,
        "width": meta.width,
        "height": meta.height,
        "video_codec": meta.video_codec,
        "audio_codec": meta.audio_codec,
        "ffprobe_available": meta.ffprobe_available,
    }


@router.get("/{video_id}")
def get_video(video_id: int, db: Session = Depends(get_db)):
    """Get single video job details."""
    video = db.query(VideoJob).filter(VideoJob.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video job not found")
    return {
        "id": video.id,
        "account_id": video.account_id,
        "filename": video.filename,
        "source": video.source,
        "source_reference": video.source_reference,
        "caption": video.caption,
        "hashtags": video.hashtags,
        "sequence_number": video.sequence_number,
        "scheduled_at": video.scheduled_at.isoformat() if video.scheduled_at else None,
        "status": video.status,
        "retry_count": video.retry_count,
        "r2_object_key": video.r2_object_key,
        "instagram_container_id": video.instagram_container_id,
        "instagram_media_id": video.instagram_media_id,
        "last_error": video.last_error,
        "created_at": video.created_at.isoformat() if video.created_at else None,
    }


@router.patch("/{video_id}")
def update_video(video_id: int, payload: VideoUpdateSchema, db: Session = Depends(get_db)):
    """Update pending video metadata (captions, hashtags, scheduled time)."""
    video = db.query(VideoJob).filter(VideoJob.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video job not found")

    update_dict = payload.model_dump(exclude_unset=True)
    if "scheduled_at" in update_dict and update_dict["scheduled_at"] is not None:
        if video.status != JobStatus.PENDING.value:
            raise HTTPException(status_code=400, detail="Only PENDING jobs can be rescheduled.")
        parsed = datetime.fromisoformat(update_dict["scheduled_at"].replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        update_dict["scheduled_at"] = parsed.astimezone(timezone.utc)

    for key, value in update_dict.items():
        setattr(video, key, value)

    db.commit()
    db.refresh(video)
    return {"message": "Video updated successfully", "id": video.id}


@router.delete("/{video_id}")
def delete_video(video_id: int, db: Session = Depends(get_db)):
    """Remove a video job from the queue without ever deleting the local video file."""
    video = db.query(VideoJob).filter(VideoJob.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video job not found")

    db.delete(video)
    db.commit()
    logger.info(f"Deleted video job {video_id} (local file untouched)")
    return {"message": "Video job deleted successfully", "id": video_id}
