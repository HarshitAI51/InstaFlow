"""Tests for multi-account scheduling, Cloudflare R2 temporary storage, CSV import, and publishing safety."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.security import decrypt_token, encrypt_token
from app.database.models import (
    AccountConnectionStatus,
    Base,
    InstagramAccount,
    JobStatus,
    PublishingSetting,
    StorageCleanupStatus,
    TemporaryStorageObject,
    VideoJob,
)
from app.providers.storage.base import StorageObjectStatus, StorageUploadResult
from app.providers.storage.cloudflare_r2 import CloudflareR2Provider, build_unique_r2_key
from app.services.csv_service import CSVImportService
from app.services.publishing_service import PublishingService
from app.services.queue_service import QueueService, get_or_create_account_setting
from app.services.storage_service import TemporaryStorageService


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def _make_account(db, user_id: str, name: str, token: str = "secret_tok") -> InstagramAccount:
    acc = InstagramAccount(
        instagram_user_id=user_id,
        account_name=name,
        auth_provider="instagram",
        token_reference=encrypt_token(token),
        token_expiry=datetime.now(timezone.utc) + timedelta(days=30),
        connection_status=AccountConnectionStatus.CONNECTED.value,
    )
    db.add(acc)
    db.commit()
    db.refresh(acc)
    return acc


def test_token_encryption_roundtrip():
    plain = "IGQVJ_example_long_lived_token_12345"
    cipher = encrypt_token(plain)
    assert cipher != plain
    assert decrypt_token(cipher) == plain


def test_independent_multi_account_scheduling_same_slots(db_session, tmp_path):
    acc_a = _make_account(db_session, "1001", "creator_a")
    acc_b = _make_account(db_session, "1002", "creator_b")

    # Configure Account B with custom times; Account A keeps 12:00 / 19:00 Asia/Kolkata
    setting_b = get_or_create_account_setting(db_session, acc_b.id)
    setting_b.first_post_time = "12:00"
    setting_b.second_post_time = "19:00"
    db_session.commit()

    # Create dummy local files (must not be deleted)
    folder = tmp_path / "reels"
    folder.mkdir()
    for name in ["a1.mp4", "a2.mp4", "b1.mp4", "b2.mp4"]:
        (folder / name).write_bytes(b"fake_mp4_header_bytes_123456")

    csv_service = CSVImportService()
    csv_a = "filename,source,caption,hashtags\na1.mp4,local,Caption A1,#a1\na2.mp4,local,Caption A2,#a2\n"
    csv_b = "filename,source,caption,hashtags\nb1.mp4,local,Caption B1,#b1\nb2.mp4,local,Caption B2,#b2\n"

    res_a = csv_service.confirm_import(db_session, "a.csv", csv_a, acc_a.id, str(folder))
    res_b = csv_service.confirm_import(db_session, "b.csv", csv_b, acc_b.id, str(folder))

    assert res_a["successful_rows"] == 2
    assert res_b["successful_rows"] == 2

    jobs_a = db_session.query(VideoJob).filter(VideoJob.account_id == acc_a.id).order_by(VideoJob.sequence_number).all()
    jobs_b = db_session.query(VideoJob).filter(VideoJob.account_id == acc_b.id).order_by(VideoJob.sequence_number).all()

    # Both accounts independently get the exact same 12:00 / 19:00 slots without colliding!
    assert jobs_a[0].scheduled_at == jobs_b[0].scheduled_at
    assert jobs_a[1].scheduled_at == jobs_b[1].scheduled_at
    assert jobs_a[0].scheduled_at < jobs_a[1].scheduled_at


def test_missed_schedules_not_burst_published_and_atomic_locking(db_session):
    acc = _make_account(db_session, "2001", "missed_acct")
    past_1 = datetime.now(timezone.utc) - timedelta(days=2)
    past_2 = datetime.now(timezone.utc) - timedelta(days=1)

    j1 = VideoJob(account_id=acc.id, filename="m1.mp4", caption="m1", sequence_number=1, scheduled_at=past_1)
    j2 = VideoJob(account_id=acc.id, filename="m2.mp4", caption="m2", sequence_number=2, scheduled_at=past_2)
    db_session.add_all([j1, j2])
    db_session.commit()

    qs = QueueService()
    moved = qs.handle_missed_schedules(db_session, grace_minutes=15)
    assert moved == 2

    db_session.refresh(j1)
    db_session.refresh(j2)
    assert j1.scheduled_at.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc)
    assert j2.scheduled_at > j1.scheduled_at

    # Atomic job claiming prevents two workers from claiming the same due job
    due_job = VideoJob(
        account_id=acc.id,
        filename="due.mp4",
        caption="due",
        sequence_number=3,
        scheduled_at=datetime.now(timezone.utc) - timedelta(minutes=1),
    )
    db_session.add(due_job)
    db_session.commit()

    claim_1 = qs.claim_due_job_for_account(db_session, acc.id, "worker-1")
    claim_2 = qs.claim_due_job_for_account(db_session, acc.id, "worker-2")
    assert claim_1 is not None and claim_1.id == due_job.id
    assert claim_1.status == JobStatus.PREPARING.value
    assert claim_2 is None


def test_r2_provider_unique_keys_and_cleanup(db_session, tmp_path):
    key1 = build_unique_r2_key(1, 10, "my video (1).mp4")
    key2 = build_unique_r2_key(1, 10, "my video (1).mp4")
    assert key1 != key2
    assert "acc-1/job-10/" in key1

    # Mock boto3 S3 client on CloudflareR2Provider
    provider = CloudflareR2Provider(
        account_id="acc123",
        access_key_id="key123",
        secret_access_key="sec123",
        bucket_name="instaflow-temp",
        public_base_url="https://media.example.com",
    )
    local_file = tmp_path / "sample.mp4"
    local_file.write_bytes(b"0" * 1024)

    mock_s3 = MagicMock()
    mock_s3.head_object.return_value = {"ContentLength": 1024, "ETag": '"abc123"'}
    provider._client = mock_s3

    acc = _make_account(db_session, "3001", "r2_acct")
    job = VideoJob(
        account_id=acc.id,
        filename="sample.mp4",
        source="local",
        source_reference=str(local_file),
        caption="R2 Test",
        sequence_number=1,
    )
    db_session.add(job)
    db_session.commit()

    storage_svc = TemporaryStorageService(provider=provider)
    upload_res = storage_svc.upload_for_job(db_session, job, local_file)

    assert upload_res.public_url.startswith("https://media.example.com/")
    assert job.r2_object_key == upload_res.object_key
    mock_s3.upload_file.assert_called_once()
    mock_s3.head_object.assert_called_once()

    # Mark published and verify orphan/post-publish cleanup deletes R2 object, NOT local file
    job.status = JobStatus.PUBLISHED.value
    db_session.commit()
    cleanup_stats = storage_svc.run_orphan_cleanup(db_session)
    assert cleanup_stats["cleaned"] == 1
    mock_s3.delete_object.assert_called_once_with(Bucket="instaflow-temp", Key=upload_res.object_key)
    assert local_file.exists()  # Original local file untouched!


def test_publishing_workflow_and_uncertain_verification(db_session, tmp_path):
    acc = _make_account(db_session, "4001", "pub_acct")
    local_file = tmp_path / "reel.mp4"
    local_file.write_bytes(b"1" * 2048)

    job = VideoJob(
        account_id=acc.id,
        filename="reel.mp4",
        source="local",
        source_reference=str(local_file),
        caption="Hello Reels",
        hashtags="#coding",
        sequence_number=1,
        status=JobStatus.PREPARING.value,
    )
    db_session.add(job)
    db_session.commit()

    # Mock R2 provider & Meta Graph client
    mock_provider = MagicMock()
    mock_provider.provider_name = "cloudflare_r2"
    mock_provider.is_configured.return_value = True
    mock_provider.upload.return_value = StorageUploadResult(
        object_key="instaflow-temp/acc-1/job-1/abc_reel.mp4",
        public_url="https://media.example.com/instaflow-temp/acc-1/job-1/abc_reel.mp4",
        size_bytes=2048,
    )
    mock_provider.delete.return_value = True

    mock_ig = MagicMock()
    mock_ig.create_reel_container.return_value = "container_999"
    mock_ig.get_container_status.return_value = {"status_code": "FINISHED"}
    mock_ig.publish_container.return_value = "ig_media_777"
    mock_ig.verify_media_exists.return_value = {"id": "ig_media_777"}

    svc = PublishingService(
        storage_service=TemporaryStorageService(provider=mock_provider),
        ig_client=mock_ig,
    )
    result_job = svc.execute_job(db_session, job, require_ffprobe=False)

    assert result_job.status == JobStatus.PUBLISHED.value
    assert result_job.instagram_media_id == "ig_media_777"
    assert local_file.exists()
    mock_provider.delete.assert_called_once_with("instaflow-temp/acc-1/job-1/abc_reel.mp4")

    # Verify uncertain job check prevents duplicate posting if already PUBLISHED on Meta
    uncertain_job = VideoJob(
        account_id=acc.id,
        filename="uncertain.mp4",
        source="local",
        source_reference=str(local_file),
        caption="Uncertain",
        sequence_number=2,
        status=JobStatus.UNCERTAIN.value,
        instagram_container_id="container_already_live",
        r2_object_key="instaflow-temp/acc-1/job-2/xyz_uncertain.mp4",
    )
    db_session.add(uncertain_job)
    db_session.add(
        TemporaryStorageObject(
            account_id=acc.id,
            video_job_id=uncertain_job.id,
            object_key=uncertain_job.r2_object_key,
            size_bytes=2048,
            cleanup_status=StorageCleanupStatus.PENDING_CLEANUP.value,
        )
    )
    db_session.commit()

    mock_ig.publish_container.reset_mock()
    mock_ig.get_container_status.return_value = {"status_code": "PUBLISHED"}
    verified = svc.verify_uncertain_job(db_session, uncertain_job)

    assert verified.status == JobStatus.PUBLISHED.value
    mock_ig.publish_container.assert_not_called()  # No duplicate post!
    mock_provider.delete.assert_any_call("instaflow-temp/acc-1/job-2/xyz_uncertain.mp4")
