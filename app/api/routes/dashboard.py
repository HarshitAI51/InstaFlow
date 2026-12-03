"""Dashboard statistics and summary endpoints."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timezone
from app.api.dependencies import get_db
from app.database.models import VideoJob, JobStatus, AutomationState, PublishingSetting, PublishingLog

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    """Fetch high-level metrics for dashboard cards and status overview."""
    total_videos = db.query(VideoJob).count()
    published_count = db.query(VideoJob).filter(VideoJob.status == JobStatus.PUBLISHED.value).count()
    pending_count = db.query(VideoJob).filter(VideoJob.status.in_([JobStatus.PENDING.value, JobStatus.READY.value])).count()
    failed_count = db.query(VideoJob).filter(VideoJob.status == JobStatus.FAILED.value).count()

    # Next scheduled reel
    next_job = (
        db.query(VideoJob)
        .filter(VideoJob.status.in_([JobStatus.PENDING.value, JobStatus.READY.value]))
        .filter(VideoJob.scheduled_at != None)
        .order_by(VideoJob.scheduled_at.asc())
        .first()
    )

    next_scheduled = {
        "id": next_job.id,
        "filename": next_job.filename,
        "scheduled_at": next_job.scheduled_at.isoformat() if next_job.scheduled_at else None,
        "caption": next_job.caption[:60] + "..." if len(next_job.caption) > 60 else next_job.caption
    } if next_job else None

    # Settings and Automation State
    settings = db.query(PublishingSetting).first()
    state = db.query(AutomationState).first()

    # Recent activities (from logs or latest job status updates)
    recent_logs = (
        db.query(PublishingLog)
        .order_by(PublishingLog.created_at.desc())
        .limit(6)
        .all()
    )

    activity_feed = [
        {
            "id": log.id,
            "job_id": log.video_job_id,
            "action": log.action,
            "result": log.result,
            "error_message": log.error_message,
            "created_at": log.created_at.isoformat() if log.created_at else None
        }
        for log in recent_logs
    ]

    return {
        "total_videos": total_videos,
        "published_videos": published_count,
        "pending_videos": pending_count,
        "failed_videos": failed_count,
        "next_scheduled_reel": next_scheduled,
        "daily_publishing_limit": settings.daily_limit if settings else 2,
        "first_post_time": settings.first_post_time if settings else "12:00",
        "second_post_time": settings.second_post_time if settings else "19:00",
        "timezone": settings.timezone if settings else "Asia/Kolkata",
        "automation_status": {
            "is_running": state.is_running if state else False,
            "is_paused": state.is_paused if state else False,
            "started_at": state.started_at.isoformat() if state and state.started_at else None
        },
        "recent_activity": activity_feed
    }
