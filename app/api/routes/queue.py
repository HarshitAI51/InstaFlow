"""Multi-account queue management, retry, verification, and automation controls."""
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.core.logging import logger
from app.database.models import (
    AutomationState,
    InstagramAccount,
    JobStatus,
    PublishingLog,
    VideoJob,
)
from app.services.publishing_service import PublishingService
from app.services.queue_service import QueueService

router = APIRouter(prefix="/queue", tags=["Queue"])


class RescheduleRequest(BaseModel):
    scheduled_at: str


class ReorderRequest(BaseModel):
    account_id: int
    ordered_job_ids: List[int]


@router.get("")
def get_queue(
    account_id: Optional[int] = Query(None, description="Filter queue by Instagram account ID"),
    include_failed: bool = Query(False, description="Also include FAILED / UNCERTAIN jobs"),
    db: Session = Depends(get_db),
):
    """Retrieve queued and optionally failed/uncertain video jobs per account."""
    statuses = [
        JobStatus.PENDING.value,
        JobStatus.PREPARING.value,
        JobStatus.UPLOADING.value,
        JobStatus.PROCESSING.value,
        JobStatus.READY.value,
        JobStatus.PUBLISHING.value,
    ]
    if include_failed:
        statuses.extend([JobStatus.FAILED.value, JobStatus.UNCERTAIN.value])

    query = db.query(VideoJob).filter(VideoJob.status.in_(statuses))
    if account_id is not None:
        query = query.filter(VideoJob.account_id == account_id)

    jobs = query.order_by(VideoJob.scheduled_at.asc().nulls_last(), VideoJob.sequence_number.asc()).all()
    accounts = {a.id: a for a in db.query(InstagramAccount).all()}
    state = db.query(AutomationState).first()

    return {
        "automation": {
            "is_running": state.is_running if state else False,
            "is_paused": state.is_paused if state else False,
            "started_at": state.started_at.isoformat() if state and state.started_at else None,
        },
        "total_queued": len(jobs),
        "queue": [
            {
                "id": job.id,
                "account_id": job.account_id,
                "account_name": accounts[job.account_id].account_name if job.account_id in accounts else None,
                "sequence_number": job.sequence_number,
                "filename": job.filename,
                "source": job.source,
                "source_reference": job.source_reference,
                "caption": job.caption,
                "hashtags": job.hashtags,
                "status": job.status,
                "scheduled_at": job.scheduled_at.isoformat() if job.scheduled_at else None,
                "retry_count": job.retry_count,
                "r2_object_key": job.r2_object_key,
                "instagram_container_id": job.instagram_container_id,
                "last_error": job.last_error,
            }
            for job in jobs
        ],
    }


@router.post("/start")
def start_automation(db: Session = Depends(get_db)):
    """Start automated multi-account queue publishing."""
    state = db.query(AutomationState).first()
    if not state:
        state = AutomationState(is_running=True, is_paused=False, started_at=datetime.now(timezone.utc))
        db.add(state)
    else:
        state.is_running = True
        state.is_paused = False
        if not state.started_at:
            state.started_at = datetime.now(timezone.utc)

    db.add(PublishingLog(action="AUTOMATION_START", result="SUCCESS"))
    db.commit()
    logger.info("Global automation started by user")
    return {"message": "Automation started successfully", "is_running": True, "is_paused": False}


@router.post("/pause")
def pause_automation(db: Session = Depends(get_db)):
    """Pause global automated queue publishing."""
    state = db.query(AutomationState).first()
    if not state or not state.is_running:
        raise HTTPException(status_code=400, detail="Automation is not currently running")

    state.is_paused = True
    db.add(PublishingLog(action="AUTOMATION_PAUSE", result="SUCCESS"))
    db.commit()
    logger.info("Global automation paused by user")
    return {"message": "Automation paused successfully", "is_running": True, "is_paused": True}


@router.post("/resume")
def resume_automation(db: Session = Depends(get_db)):
    """Resume global automated queue publishing."""
    state = db.query(AutomationState).first()
    if not state:
        raise HTTPException(status_code=400, detail="Automation state not found")

    state.is_running = True
    state.is_paused = False
    db.add(PublishingLog(action="AUTOMATION_RESUME", result="SUCCESS"))
    db.commit()
    logger.info("Global automation resumed by user")
    return {"message": "Automation resumed successfully", "is_running": True, "is_paused": False}


@router.post("/{job_id}/retry")
def retry_or_verify_job(job_id: int, db: Session = Depends(get_db)):
    """
    Safely retry a FAILED job, or verify Meta container state first if job is UNCERTAIN
    to guarantee no duplicate Reels are posted.
    """
    job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Video job not found")

    if job.status == JobStatus.UNCERTAIN.value:
        updated = PublishingService().verify_uncertain_job(db, job)
        return {
            "message": f"Verified uncertain job status: {updated.status}",
            "status": updated.status,
            "instagram_media_id": updated.instagram_media_id,
        }

    if job.status not in (JobStatus.FAILED.value, JobStatus.CANCELLED.value):
        raise HTTPException(status_code=400, detail=f"Job in status '{job.status}' cannot be retried.")

    job.status = JobStatus.PENDING.value
    job.locked_by = None
    job.locked_at = None
    job.last_error = None
    job.scheduled_at = None
    db.commit()
    if job.account_id:
        QueueService().assign_schedules_for_account(db, job.account_id)
    db.refresh(job)
    return {
        "message": "Job re-queued into next available account slot",
        "id": job.id,
        "status": job.status,
        "scheduled_at": job.scheduled_at.isoformat() if job.scheduled_at else None,
    }


@router.post("/{job_id}/reschedule")
def reschedule_job(job_id: int, payload: RescheduleRequest, db: Session = Depends(get_db)):
    """Manually adjust the scheduled timestamp of a PENDING job."""
    job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Video job not found")
    if job.status != JobStatus.PENDING.value:
        raise HTTPException(status_code=400, detail="Only PENDING jobs can be rescheduled.")

    try:
        parsed_dt = datetime.fromisoformat(payload.scheduled_at.replace("Z", "+00:00"))
        if parsed_dt.tzinfo is None:
            parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid ISO datetime: {exc}") from exc

    job.scheduled_at = parsed_dt.astimezone(timezone.utc)
    db.commit()
    return {"message": "Job rescheduled", "id": job.id, "scheduled_at": job.scheduled_at.isoformat()}


@router.post("/reorder")
def reorder_account_queue(payload: ReorderRequest, db: Session = Depends(get_db)):
    """Reorder pending jobs for an account and recalculate its daily publishing slots."""
    jobs = (
        db.query(VideoJob)
        .filter(VideoJob.account_id == payload.account_id)
        .filter(VideoJob.status == JobStatus.PENDING.value)
        .all()
    )
    job_map = {j.id: j for j in jobs}
    seq = 1
    for jid in payload.ordered_job_ids:
        if jid in job_map:
            job_map[jid].sequence_number = seq
            seq += 1
    for j in jobs:
        if j.id not in payload.ordered_job_ids:
            j.sequence_number = seq
            seq += 1
    db.commit()

    count = QueueService().reschedule_account_queue(db, payload.account_id)
    return {"message": "Queue reordered and slots recalculated", "rescheduled_count": count}
