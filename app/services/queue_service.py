"""Account-aware publishing queue, slot scheduling, and atomic job claiming."""
from datetime import datetime, time, timedelta, timezone
from typing import Dict, List, Optional
import pytz
from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.database.models import (
    AccountConnectionStatus,
    InstagramAccount,
    JobStatus,
    PublishingLog,
    PublishingSetting,
    VideoJob,
)


def _parse_hhmm(value: str, fallback: str) -> time:
    raw = (value or fallback).strip()
    parts = raw.split(":")
    try:
        return time(hour=int(parts[0]), minute=int(parts[1]))
    except (ValueError, IndexError):
        fb = fallback.split(":")
        return time(hour=int(fb[0]), minute=int(fb[1]))


def get_or_create_account_setting(db: Session, account_id: int) -> PublishingSetting:
    """Return independent publishing settings for an account, cloning global defaults if absent."""
    setting = (
        db.query(PublishingSetting)
        .filter(PublishingSetting.account_id == account_id)
        .first()
    )
    if setting:
        return setting

    global_template = (
        db.query(PublishingSetting)
        .filter(PublishingSetting.account_id.is_(None))
        .first()
    )
    setting = PublishingSetting(
        account_id=account_id,
        daily_post_limit=global_template.daily_post_limit if global_template else settings.DEFAULT_DAILY_LIMIT,
        first_post_time=global_template.first_post_time if global_template else settings.DEFAULT_FIRST_POST_TIME,
        second_post_time=global_template.second_post_time if global_template else settings.DEFAULT_SECOND_POST_TIME,
        timezone=global_template.timezone if global_template else settings.DEFAULT_TIMEZONE,
        retry_limit=global_template.retry_limit if global_template else settings.DEFAULT_RETRY_LIMIT,
        enabled=True,
    )
    db.add(setting)
    db.commit()
    db.refresh(setting)
    return setting


class QueueService:
    """Computes independent daily slots per Instagram account and safely locks due jobs."""

    def _build_daily_slot_times(self, setting: PublishingSetting) -> List[time]:
        """Generate ordered daily posting times based on daily_post_limit."""
        t1 = _parse_hhmm(setting.first_post_time, "12:00")
        t2 = _parse_hhmm(setting.second_post_time, "19:00")
        limit = max(1, setting.daily_post_limit)

        if limit == 1:
            return [t1]
        if limit == 2:
            return sorted([t1, t2])

        # For > 2 posts/day, distribute extra slots between t1 and t2 or hourly after t1
        slots = [t1, t2]
        base_minutes = t1.hour * 60 + t1.minute
        end_minutes = t2.hour * 60 + t2.minute
        if end_minutes <= base_minutes:
            end_minutes = base_minutes + 12 * 60
        step = max(30, (end_minutes - base_minutes) // (limit - 1))
        generated = []
        for idx in range(limit):
            total_min = min(23 * 60 + 55, base_minutes + idx * step)
            generated.append(time(hour=total_min // 60, minute=total_min % 60))
        return generated

    def _next_available_slots(
        self,
        db: Session,
        account_id: int,
        count: int,
        start_from_utc: Optional[datetime] = None,
        exclude_job_ids: Optional[set[int]] = None,
    ) -> List[datetime]:
        """Find `count` upcoming unoccupied UTC slot timestamps for one account."""
        if count <= 0:
            return []

        setting = get_or_create_account_setting(db, account_id)
        try:
            tz = pytz.timezone(setting.timezone or settings.DEFAULT_TIMEZONE)
        except pytz.UnknownTimeZoneError:
            tz = pytz.timezone(settings.DEFAULT_TIMEZONE)

        slot_times = self._build_daily_slot_times(setting)
        now_utc = start_from_utc or datetime.now(timezone.utc)
        now_local = now_utc.astimezone(tz)

        # Collect already occupied slot keys (in account's local time rounded to minute)
        existing_query = (
            db.query(VideoJob)
            .filter(VideoJob.account_id == account_id)
            .filter(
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
            )
            .filter(VideoJob.scheduled_at.isnot(None))
        )
        if exclude_job_ids:
            existing_query = existing_query.filter(~VideoJob.id.in_(exclude_job_ids))

        occupied_slots = set()
        for existing in existing_query.all():
            dt = existing.scheduled_at
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            local_dt = dt.astimezone(tz)
            occupied_slots.add(local_dt.strftime("%Y-%m-%d %H:%M"))

        assigned: List[datetime] = []
        day_offset = 0
        while len(assigned) < count and day_offset < 3650:
            candidate_date = (now_local + timedelta(days=day_offset)).date()
            for slot_t in slot_times:
                naive_dt = datetime.combine(candidate_date, slot_t)
                local_slot = tz.localize(naive_dt)
                if local_slot <= now_local:
                    continue
                slot_key = local_slot.strftime("%Y-%m-%d %H:%M")
                if slot_key in occupied_slots:
                    continue
                occupied_slots.add(slot_key)
                assigned.append(local_slot.astimezone(timezone.utc))
                if len(assigned) == count:
                    break
            day_offset += 1

        return assigned

    def assign_schedules_for_account(self, db: Session, account_id: int) -> int:
        """Assign schedule timestamps to unscheduled PENDING jobs for an account in sequence order."""
        unscheduled = (
            db.query(VideoJob)
            .filter(VideoJob.account_id == account_id)
            .filter(VideoJob.status == JobStatus.PENDING.value)
            .filter(VideoJob.scheduled_at.is_(None))
            .order_by(VideoJob.sequence_number.asc(), VideoJob.id.asc())
            .all()
        )
        if not unscheduled:
            return 0

        slots = self._next_available_slots(db, account_id, len(unscheduled))
        for job, slot_utc in zip(unscheduled, slots):
            job.scheduled_at = slot_utc
        db.commit()
        logger.info(f"Assigned {len(unscheduled)} independent schedule slots for account {account_id}")
        return len(unscheduled)

    def reschedule_account_queue(self, db: Session, account_id: int) -> int:
        """Recompute all future PENDING job timestamps for an account (e.g. after settings/order change)."""
        pending_jobs = (
            db.query(VideoJob)
            .filter(VideoJob.account_id == account_id)
            .filter(VideoJob.status == JobStatus.PENDING.value)
            .order_by(VideoJob.sequence_number.asc(), VideoJob.id.asc())
            .all()
        )
        if not pending_jobs:
            return 0

        exclude_ids = {j.id for j in pending_jobs}
        slots = self._next_available_slots(
            db,
            account_id,
            len(pending_jobs),
            exclude_job_ids=exclude_ids,
        )
        for job, slot_utc in zip(pending_jobs, slots):
            job.scheduled_at = slot_utc
        db.commit()
        return len(pending_jobs)

    def handle_missed_schedules(self, db: Session, grace_minutes: Optional[int] = None) -> int:
        """
        Safely reschedule missed PENDING jobs older than the grace window so restarting
        after computer downtime never burst-publishes all missed Reels at once.
        """
        grace = grace_minutes if grace_minutes is not None else settings.MISSED_JOB_GRACE_MINUTES
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=grace)

        missed_jobs = (
            db.query(VideoJob)
            .filter(VideoJob.status == JobStatus.PENDING.value)
            .filter(VideoJob.scheduled_at.isnot(None))
            .filter(VideoJob.scheduled_at < cutoff)
            .order_by(VideoJob.account_id.asc(), VideoJob.sequence_number.asc(), VideoJob.id.asc())
            .all()
        )
        if not missed_jobs:
            return 0

        jobs_by_account: Dict[int, List[VideoJob]] = {}
        for job in missed_jobs:
            acc_id = job.account_id or 0
            jobs_by_account.setdefault(acc_id, []).append(job)

        rescheduled_count = 0
        for acc_id, acc_jobs in jobs_by_account.items():
            if acc_id == 0:
                continue
            exclude_ids = {j.id for j in acc_jobs}
            new_slots = self._next_available_slots(
                db,
                acc_id,
                len(acc_jobs),
                exclude_job_ids=exclude_ids,
            )
            for job, new_slot in zip(acc_jobs, new_slots):
                old_time = job.scheduled_at.isoformat() if job.scheduled_at else "unknown"
                job.scheduled_at = new_slot
                db.add(
                    PublishingLog(
                        account_id=acc_id,
                        video_job_id=job.id,
                        action="MISSED_RESCHEDULED",
                        result="SUCCESS",
                        error_message=f"Missed slot {old_time}; moved to {new_slot.isoformat()}",
                    )
                )
                rescheduled_count += 1

        db.commit()
        if rescheduled_count:
            logger.info(f"Rescheduled {rescheduled_count} missed jobs safely to future slots.")
        return rescheduled_count

    def claim_due_job_for_account(
        self,
        db: Session,
        account_id: int,
        worker_id: str,
    ) -> Optional[VideoJob]:
        """
        Atomically claim at most one due PENDING job for a given account using an
        optimistic conditional SQL UPDATE so duplicate execution is impossible.
        """
        now_utc = datetime.now(timezone.utc)
        candidate = (
            db.query(VideoJob)
            .join(InstagramAccount, VideoJob.account_id == InstagramAccount.id)
            .filter(VideoJob.account_id == account_id)
            .filter(InstagramAccount.connection_status == AccountConnectionStatus.CONNECTED.value)
            .filter(InstagramAccount.is_paused.is_(False))
            .filter(VideoJob.status == JobStatus.PENDING.value)
            .filter(VideoJob.scheduled_at.isnot(None))
            .filter(VideoJob.scheduled_at <= now_utc)
            .order_by(VideoJob.scheduled_at.asc(), VideoJob.sequence_number.asc())
            .first()
        )
        if not candidate:
            return None

        updated_rows = (
            db.query(VideoJob)
            .filter(
                and_(
                    VideoJob.id == candidate.id,
                    VideoJob.status == JobStatus.PENDING.value,
                    VideoJob.locked_by.is_(None),
                )
            )
            .update(
                {
                    VideoJob.status: JobStatus.PREPARING.value,
                    VideoJob.locked_by: worker_id,
                    VideoJob.locked_at: now_utc,
                },
                synchronize_session=False,
            )
        )
        db.commit()
        if updated_rows != 1:
            return None

        db.refresh(candidate)
        return candidate

    def release_stale_locks(self, db: Session, stale_minutes: int = 30) -> int:
        """
        Crash recovery on startup:
        - Jobs locked in PREPARING/UPLOADING (before Meta publish) revert to PENDING so they can retry.
        - Jobs stuck in PROCESSING/PUBLISHING (where Meta container may already exist) move to UNCERTAIN
          so verification runs before any retry, preventing duplicate posts.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=stale_minutes)
        released = 0

        pre_publish_jobs = (
            db.query(VideoJob)
            .filter(VideoJob.status.in_([JobStatus.PREPARING.value, JobStatus.UPLOADING.value]))
            .filter((VideoJob.locked_at.is_(None)) | (VideoJob.locked_at <= cutoff) | (stale_minutes == 0))
            .all()
        )
        for job in pre_publish_jobs:
            job.status = JobStatus.PENDING.value
            job.locked_by = None
            job.locked_at = None
            job.last_error = "Recovered after unexpected shutdown before Meta publish."
            db.add(
                PublishingLog(
                    account_id=job.account_id,
                    video_job_id=job.id,
                    action="CRASH_RECOVERY",
                    result="REQUEUED",
                    error_message=job.last_error,
                )
            )
            released += 1

        in_flight_jobs = (
            db.query(VideoJob)
            .filter(VideoJob.status.in_([JobStatus.PROCESSING.value, JobStatus.READY.value, JobStatus.PUBLISHING.value]))
            .filter((VideoJob.locked_at.is_(None)) | (VideoJob.locked_at <= cutoff) | (stale_minutes == 0))
            .all()
        )
        for job in in_flight_jobs:
            job.status = JobStatus.UNCERTAIN.value
            job.locked_by = None
            job.locked_at = None
            job.last_error = "Interrupted during Meta container processing/publishing. Verify container status before retry."
            db.add(
                PublishingLog(
                    account_id=job.account_id,
                    video_job_id=job.id,
                    action="CRASH_RECOVERY",
                    result="MARKED_UNCERTAIN",
                    error_message=job.last_error,
                )
            )
            released += 1

        if released:
            db.commit()
            logger.warning(f"Crash recovery updated {released} interrupted jobs.")
        return released
