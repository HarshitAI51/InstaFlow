"""Queue management and automation control endpoints."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.dependencies import get_db
from app.database.models import VideoJob, AutomationState, JobStatus, PublishingLog
from app.core.logging import logger

router = APIRouter(prefix="/queue", tags=["Queue"])


@router.get("")
def get_queue(db: Session = Depends(get_db)):
    """Retrieve all upcoming scheduled and pending video jobs."""
    jobs = (
        db.query(VideoJob)
        .filter(VideoJob.status.in_([JobStatus.PENDING.value, JobStatus.PREPARING.value, JobStatus.READY.value]))
        .order_by(VideoJob.sequence_number.asc(), VideoJob.scheduled_at.asc().nulls_last())
        .all()
    )

    state = db.query(AutomationState).first()

    return {
        "automation": {
            "is_running": state.is_running if state else False,
            "is_paused": state.is_paused if state else False,
            "started_at": state.started_at.isoformat() if state and state.started_at else None
        },
        "total_queued": len(jobs),
        "queue": [
            {
                "id": job.id,
                "sequence_number": job.sequence_number,
                "filename": job.filename,
                "source": job.source,
                "source_reference": job.source_reference,
                "caption": job.caption,
                "hashtags": job.hashtags,
                "status": job.status,
                "scheduled_at": job.scheduled_at.isoformat() if job.scheduled_at else None,
                "retry_count": job.retry_count
            }
            for job in jobs
        ]
    }


@router.post("/start")
def start_automation(db: Session = Depends(get_db)):
    """Start automated queue publishing."""
    state = db.query(AutomationState).first()
    if not state:
        state = AutomationState(is_running=True, is_paused=False, started_at=datetime.now(timezone.utc))
        db.add(state)
    else:
        state.is_running = True
        state.is_paused = False
        if not state.started_at:
            state.started_at = datetime.now(timezone.utc)

    # Log action
    log = PublishingLog(action="AUTOMATION_START", result="SUCCESS", error_message=None)
    db.add(log)
    db.commit()
    logger.info("Automation started by user")
    return {"message": "Automation started successfully", "is_running": True, "is_paused": False}


@router.post("/pause")
def pause_automation(db: Session = Depends(get_db)):
    """Pause automated queue publishing."""
    state = db.query(AutomationState).first()
    if not state or not state.is_running:
        raise HTTPException(status_code=400, detail="Automation is not currently running")

    state.is_paused = True
    log = PublishingLog(action="AUTOMATION_PAUSE", result="SUCCESS", error_message=None)
    db.add(log)
    db.commit()
    logger.info("Automation paused by user")
    return {"message": "Automation paused successfully", "is_running": True, "is_paused": True}


@router.post("/resume")
def resume_automation(db: Session = Depends(get_db)):
    """Resume automated queue publishing."""
    state = db.query(AutomationState).first()
    if not state:
        raise HTTPException(status_code=400, detail="Automation state not found")

    state.is_running = True
    state.is_paused = False
    log = PublishingLog(action="AUTOMATION_RESUME", result="SUCCESS", error_message=None)
    db.add(log)
    db.commit()
    logger.info("Automation resumed by user")
    return {"message": "Automation resumed successfully", "is_running": True, "is_paused": False}
