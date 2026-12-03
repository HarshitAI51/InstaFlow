"""Publishing history and logs endpoints."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from app.api.dependencies import get_db
from app.database.models import PublishingLog, VideoJob
from app.core.logging import logger

router = APIRouter(prefix="/history", tags=["History"])


@router.get("")
def get_publishing_history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Retrieve publishing audit logs and results."""
    query = db.query(PublishingLog).order_by(PublishingLog.created_at.desc())
    total = query.count()
    logs = query.offset(offset).limit(limit).all()

    return {
        "total": total,
        "logs": [
            {
                "id": log.id,
                "video_job_id": log.video_job_id,
                "action": log.action,
                "result": log.result,
                "error_message": log.error_message,
                "created_at": log.created_at.isoformat() if log.created_at else None
            }
            for log in logs
        ]
    }


@router.get("/{history_id}")
def get_history_entry(history_id: int, db: Session = Depends(get_db)):
    """Get single history entry with associated job information."""
    log = db.query(PublishingLog).filter(PublishingLog.id == history_id).first()
    if not log:
        raise HTTPException(status_code=404, detail="Log entry not found")

    job_data = None
    if log.video_job_id:
        job = db.query(VideoJob).filter(VideoJob.id == log.video_job_id).first()
        if job:
            job_data = {
                "id": job.id,
                "filename": job.filename,
                "caption": job.caption,
                "status": job.status,
                "instagram_media_id": job.instagram_media_id
            }

    return {
        "id": log.id,
        "video_job_id": log.video_job_id,
        "action": log.action,
        "result": log.result,
        "error_message": log.error_message,
        "created_at": log.created_at.isoformat() if log.created_at else None,
        "job": job_data
    }
