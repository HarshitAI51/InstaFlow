"""Account-aware publishing history and audit log endpoints."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.database.models import InstagramAccount, PublishingLog, VideoJob

router = APIRouter(prefix="/history", tags=["History"])


@router.get("")
def get_publishing_history(
    account_id: Optional[int] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Retrieve publishing audit logs, optionally filtered by account."""
    query = db.query(PublishingLog)
    if account_id is not None:
        query = query.filter(PublishingLog.account_id == account_id)

    query = query.order_by(PublishingLog.created_at.desc())
    total = query.count()
    logs = query.offset(offset).limit(limit).all()

    accounts = {a.id: a.account_name for a in db.query(InstagramAccount).all()}
    job_ids = {l.video_job_id for l in logs if l.video_job_id}
    jobs = (
        {j.id: j for j in db.query(VideoJob).filter(VideoJob.id.in_(job_ids)).all()}
        if job_ids
        else {}
    )

    return {
        "total": total,
        "logs": [
            {
                "id": log.id,
                "account_id": log.account_id,
                "account_name": accounts.get(log.account_id),
                "video_job_id": log.video_job_id,
                "filename": jobs[log.video_job_id].filename if log.video_job_id in jobs else None,
                "job_status": jobs[log.video_job_id].status if log.video_job_id in jobs else None,
                "instagram_media_id": jobs[log.video_job_id].instagram_media_id if log.video_job_id in jobs else None,
                "action": log.action,
                "result": log.result,
                "error_message": log.error_message,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in logs
        ],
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
                "account_id": job.account_id,
                "filename": job.filename,
                "caption": job.caption,
                "status": job.status,
                "instagram_media_id": job.instagram_media_id,
            }

    return {
        "id": log.id,
        "account_id": log.account_id,
        "video_job_id": log.video_job_id,
        "action": log.action,
        "result": log.result,
        "error_message": log.error_message,
        "created_at": log.created_at.isoformat() if log.created_at else None,
        "job": job_data,
    }
