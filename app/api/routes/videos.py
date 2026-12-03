"""Video library and scanning endpoints."""
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.api.dependencies import get_db
from app.database.models import VideoJob, JobStatus
from app.core.logging import logger

router = APIRouter(prefix="/videos", tags=["Videos"])

VALID_EXTENSIONS = {".mp4", ".mov", ".m4v"}


class VideoUpdateSchema(BaseModel):
    caption: Optional[str] = None
    hashtags: Optional[str] = None
    scheduled_at: Optional[str] = None


class FolderScanRequest(BaseModel):
    folder_path: str


@router.get("")
def list_videos(
    status: Optional[str] = Query(None, description="Filter by status: PENDING, PUBLISHED, etc."),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """List videos in the library with pagination and status filters."""
    query = db.query(VideoJob)
    if status:
        query = query.filter(VideoJob.status == status.upper())

    total = query.count()
    items = query.order_by(VideoJob.created_at.desc()).offset(offset).limit(limit).all()

    return {
        "total": total,
        "items": [
            {
                "id": v.id,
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
                "instagram_media_id": v.instagram_media_id,
                "last_error": v.last_error,
                "created_at": v.created_at.isoformat() if v.created_at else None
            }
            for v in items
        ]
    }


@router.post("/scan")
def scan_folder(payload: FolderScanRequest):
    """Scan a local directory for compatible video files and metadata."""
    folder = Path(payload.folder_path)
    if not folder.exists() or not folder.is_dir():
        raise HTTPException(status_code=400, detail=f"Folder does not exist or is not a directory: {payload.folder_path}")

    found_videos = []
    for file_path in folder.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in VALID_EXTENSIONS:
            stat = file_path.stat()
            found_videos.append({
                "filename": file_path.name,
                "absolute_path": str(file_path.resolve()),
                "size_bytes": stat.st_size,
                "size_mb": round(stat.st_size / (1024 * 1024), 2),
                "extension": file_path.suffix.lower()
            })

    return {
        "folder_path": str(folder.resolve()),
        "total_found": len(found_videos),
        "videos": found_videos
    }


@router.get("/{video_id}")
def get_video(video_id: int, db: Session = Depends(get_db)):
    """Get single video job details."""
    video = db.query(VideoJob).filter(VideoJob.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video job not found")
    return {
        "id": video.id,
        "filename": video.filename,
        "source": video.source,
        "source_reference": video.source_reference,
        "caption": video.caption,
        "hashtags": video.hashtags,
        "sequence_number": video.sequence_number,
        "scheduled_at": video.scheduled_at.isoformat() if video.scheduled_at else None,
        "status": video.status,
        "retry_count": video.retry_count,
        "instagram_media_id": video.instagram_media_id,
        "last_error": video.last_error,
        "created_at": video.created_at.isoformat() if video.created_at else None
    }


@router.patch("/{video_id}")
def update_video(video_id: int, payload: VideoUpdateSchema, db: Session = Depends(get_db)):
    """Update video metadata (captions, hashtags, scheduled time)."""
    video = db.query(VideoJob).filter(VideoJob.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video job not found")

    update_dict = payload.model_dump(exclude_unset=True)
    for key, value in update_dict.items():
        setattr(video, key, value)

    db.commit()
    db.refresh(video)
    return {"message": "Video updated successfully", "id": video.id}


@router.delete("/{video_id}")
def delete_video(video_id: int, db: Session = Depends(get_db)):
    """Delete a video job from the system."""
    video = db.query(VideoJob).filter(VideoJob.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video job not found")

    db.delete(video)
    db.commit()
    logger.info(f"Deleted video job {video_id}")
    return {"message": "Video job deleted successfully", "id": video_id}
