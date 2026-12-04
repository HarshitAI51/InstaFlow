"""Multi-account dashboard statistics, storage monitoring, and summary endpoints."""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.database.models import (
    AccountConnectionStatus,
    AutomationState,
    InstagramAccount,
    JobStatus,
    PublishingLog,
    PublishingSetting,
    VideoJob,
)
from app.services.queue_service import get_or_create_account_setting
from app.services.storage_service import TemporaryStorageService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats")
def get_dashboard_stats(
    account_id: Optional[int] = Query(None, description="Filter metrics by Instagram account ID"),
    db: Session = Depends(get_db),
):
    """Fetch overview or account-specific metrics, next scheduled Reel, and R2 storage status."""
    accounts = db.query(InstagramAccount).order_by(InstagramAccount.created_at.asc()).all()
    connected_accounts = [
        a for a in accounts if a.connection_status == AccountConnectionStatus.CONNECTED.value
    ]

    job_query = db.query(VideoJob)
    log_query = db.query(PublishingLog)
    if account_id is not None:
        job_query = job_query.filter(VideoJob.account_id == account_id)
        log_query = log_query.filter(PublishingLog.account_id == account_id)

    total_videos = job_query.count()
    published_count = job_query.filter(VideoJob.status == JobStatus.PUBLISHED.value).count()
    pending_count = job_query.filter(
        VideoJob.status.in_(
            [
                JobStatus.PENDING.value,
                JobStatus.PREPARING.value,
                JobStatus.UPLOADING.value,
                JobStatus.PROCESSING.value,
                JobStatus.READY.value,
                JobStatus.PUBLISHING.value,
            ]
        )
    ).count()
    failed_count = job_query.filter(
        VideoJob.status.in_([JobStatus.FAILED.value, JobStatus.UNCERTAIN.value])
    ).count()

    next_job = (
        job_query.filter(VideoJob.status.in_([JobStatus.PENDING.value, JobStatus.READY.value]))
        .filter(VideoJob.scheduled_at.isnot(None))
        .order_by(VideoJob.scheduled_at.asc())
        .first()
    )

    next_account_name = None
    if next_job and next_job.account_id:
        acc_obj = next((a for a in accounts if a.id == next_job.account_id), None)
        next_account_name = acc_obj.account_name if acc_obj else None

    next_scheduled = (
        {
            "id": next_job.id,
            "account_id": next_job.account_id,
            "account_name": next_account_name,
            "filename": next_job.filename,
            "scheduled_at": next_job.scheduled_at.isoformat() if next_job.scheduled_at else None,
            "caption": next_job.caption[:60] + "..." if len(next_job.caption) > 60 else next_job.caption,
        }
        if next_job
        else None
    )

    # Resolve schedule overview (account-specific or aggregate capacity)
    if account_id is not None:
        setting = get_or_create_account_setting(db, account_id)
        daily_limit = setting.daily_post_limit
        first_post_time = setting.first_post_time
        second_post_time = setting.second_post_time
        timezone_str = setting.timezone
    else:
        global_setting = db.query(PublishingSetting).filter(PublishingSetting.account_id.is_(None)).first()
        if accounts:
            acc_settings = [get_or_create_account_setting(db, a.id) for a in accounts]
            daily_limit = sum(s.daily_post_limit for s in acc_settings if s.enabled)
        else:
            daily_limit = global_setting.daily_post_limit if global_setting else 2
        first_post_time = global_setting.first_post_time if global_setting else "12:00"
        second_post_time = global_setting.second_post_time if global_setting else "19:00"
        timezone_str = global_setting.timezone if global_setting else "Asia/Kolkata"

    state = db.query(AutomationState).first()
    recent_logs = log_query.order_by(PublishingLog.created_at.desc()).limit(8).all()
    acc_map = {a.id: a.account_name for a in accounts}

    storage_summary = TemporaryStorageService().get_monitoring_summary(db)

    return {
        "selected_account_id": account_id,
        "total_accounts": len(accounts),
        "connected_accounts": len(connected_accounts),
        "total_videos": total_videos,
        "published_videos": published_count,
        "pending_videos": pending_count,
        "failed_videos": failed_count,
        "next_scheduled_reel": next_scheduled,
        "daily_publishing_limit": daily_limit,
        "first_post_time": first_post_time,
        "second_post_time": second_post_time,
        "timezone": timezone_str,
        "automation_status": {
            "is_running": state.is_running if state else False,
            "is_paused": state.is_paused if state else False,
            "started_at": state.started_at.isoformat() if state and state.started_at else None,
        },
        "storage_monitoring": storage_summary,
        "recent_activity": [
            {
                "id": log.id,
                "account_id": log.account_id,
                "account_name": acc_map.get(log.account_id),
                "job_id": log.video_job_id,
                "action": log.action,
                "result": log.result,
                "error_message": log.error_message,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in recent_logs
        ],
    }
