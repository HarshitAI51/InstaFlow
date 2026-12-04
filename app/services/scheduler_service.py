"""APScheduler persistent background automation engine (multi-account safe)."""
import uuid
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.logging import logger
from app.database.models import AccountConnectionStatus, AutomationState, InstagramAccount
from app.database.session import SessionLocal
from app.services.publishing_service import PublishingService
from app.services.queue_service import QueueService, get_or_create_account_setting
from app.services.storage_service import TemporaryStorageService


class SchedulerService:
    """Runs persistent database-backed publishing ticks and R2 orphan cleanup."""

    def __init__(self):
        self.worker_id = f"worker-{uuid.uuid4().hex[:8]}"
        self.scheduler = BackgroundScheduler(timezone="UTC")
        self.queue_service = QueueService()
        self.publishing_service = PublishingService()
        self.storage_service = TemporaryStorageService()
        self._started = False

    def startup(self) -> None:
        """Recover from crashes, reschedule missed offline slots, and start APScheduler."""
        if self._started:
            return

        db = SessionLocal()
        try:
            self.queue_service.release_stale_locks(db)
            self.queue_service.handle_missed_schedules(db)
        finally:
            db.close()

        self.scheduler.add_job(
            self.run_publishing_tick,
            trigger=IntervalTrigger(seconds=30),
            id="instaflow_publishing_tick",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        self.scheduler.add_job(
            self.run_storage_cleanup_tick,
            trigger=IntervalTrigger(minutes=15),
            id="instaflow_r2_cleanup_tick",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        self.scheduler.start()
        self._started = True
        logger.info(f"APScheduler started (worker_id={self.worker_id}).")

    def shutdown(self) -> None:
        if self._started and self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            self._started = False
            logger.info("APScheduler shut down cleanly.")

    def run_publishing_tick(self) -> None:
        """
        Check global automation state, then independently process each connected,
        enabled, unpaused Instagram account so one account's failure never blocks another.
        """
        db = SessionLocal()
        try:
            state = db.query(AutomationState).first()
            if not state or not state.is_running or state.is_paused:
                return

            # Ensure missed jobs from downtime aren't burst-published
            self.queue_service.handle_missed_schedules(db)

            accounts = (
                db.query(InstagramAccount)
                .filter(InstagramAccount.connection_status == AccountConnectionStatus.CONNECTED.value)
                .filter(InstagramAccount.is_paused.is_(False))
                .all()
            )

            for account in accounts:
                try:
                    acc_setting = get_or_create_account_setting(db, account.id)
                    if not acc_setting.enabled:
                        continue
                    claimed_job = self.queue_service.claim_due_job_for_account(
                        db=db,
                        account_id=account.id,
                        worker_id=self.worker_id,
                    )
                    if claimed_job:
                        logger.info(
                            f"Claimed due job {claimed_job.id} ({claimed_job.filename}) "
                            f"for account @{account.account_name}"
                        )
                        self.publishing_service.execute_job(db, claimed_job)
                except Exception as exc:
                    logger.error(f"Isolated account tick error for account {account.id}: {exc}")
        finally:
            db.close()

    def run_storage_cleanup_tick(self) -> None:
        db = SessionLocal()
        try:
            self.storage_service.run_orphan_cleanup(db)
        except Exception as exc:
            logger.error(f"R2 orphan cleanup tick error: {exc}")
        finally:
            db.close()


scheduler_service = SchedulerService()
