"""SQLAlchemy models for multi-account InstaFlow."""
from enum import Enum
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class AccountConnectionStatus(str, Enum):
    CONNECTED = "CONNECTED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    DISCONNECTED = "DISCONNECTED"
    ERROR = "ERROR"


class JobStatus(str, Enum):
    PENDING = "PENDING"
    PREPARING = "PREPARING"
    UPLOADING = "UPLOADING"
    PROCESSING = "PROCESSING"
    READY = "READY"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    UNCERTAIN = "UNCERTAIN"
    CANCELLED = "CANCELLED"


class StorageCleanupStatus(str, Enum):
    ACTIVE = "ACTIVE"
    PENDING_CLEANUP = "PENDING_CLEANUP"
    CLEANED = "CLEANED"
    CLEANUP_FAILED = "CLEANUP_FAILED"


class InstagramAccount(Base):
    __tablename__ = "instagram_accounts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    instagram_user_id = Column(String(255), unique=True, nullable=False, index=True)
    account_name = Column(String(255), nullable=False)
    auth_provider = Column(String(32), nullable=False, default="instagram")  # "instagram" or "facebook"
    token_reference = Column(Text, nullable=True)  # Encrypted OAuth token
    token_expiry = Column(DateTime(timezone=True), nullable=True)
    connection_status = Column(
        String(32),
        nullable=False,
        default=AccountConnectionStatus.CONNECTED.value,
        index=True,
    )
    is_paused = Column(Boolean, nullable=False, default=False)
    last_error = Column(Text, nullable=True)
    connected_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    setting = relationship(
        "PublishingSetting",
        back_populates="account",
        uselist=False,
        cascade="all, delete-orphan",
    )
    jobs = relationship("VideoJob", back_populates="account", cascade="all, delete-orphan")
    logs = relationship("PublishingLog", back_populates="account")
    storage_objects = relationship("TemporaryStorageObject", back_populates="account")


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    account_id = Column(Integer, ForeignKey("instagram_accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    filename = Column(String(255), nullable=False)
    total_rows = Column(Integer, nullable=False, default=0)
    successful_rows = Column(Integer, nullable=False, default=0)
    failed_rows = Column(Integer, nullable=False, default=0)
    imported_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    jobs = relationship("VideoJob", back_populates="batch")


class VideoJob(Base):
    __tablename__ = "video_jobs"
    __table_args__ = (
        Index("ix_video_jobs_account_status_sched", "account_id", "status", "scheduled_at"),
        Index("ix_video_jobs_account_seq", "account_id", "sequence_number"),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    account_id = Column(
        Integer,
        ForeignKey("instagram_accounts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    batch_id = Column(Integer, ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True, index=True)
    filename = Column(String(512), nullable=False)
    source = Column(String(64), nullable=False, default="local")  # "local" or "drive"
    source_reference = Column(Text, nullable=True)  # Local file path or Drive file ID
    caption = Column(Text, nullable=False)
    hashtags = Column(Text, nullable=True)
    sequence_number = Column(Integer, nullable=False, default=0, index=True)
    scheduled_at = Column(DateTime(timezone=True), nullable=True, index=True)
    status = Column(String(32), nullable=False, default=JobStatus.PENDING.value, index=True)
    retry_count = Column(Integer, nullable=False, default=0)
    locked_by = Column(String(128), nullable=True)
    locked_at = Column(DateTime(timezone=True), nullable=True)
    r2_object_key = Column(String(512), nullable=True)
    instagram_container_id = Column(String(255), nullable=True)
    instagram_media_id = Column(String(255), nullable=True)
    last_error = Column(Text, nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    batch = relationship("ImportBatch", back_populates="jobs")
    account = relationship("InstagramAccount", back_populates="jobs")
    logs = relationship("PublishingLog", back_populates="job", cascade="all, delete-orphan")
    storage_objects = relationship("TemporaryStorageObject", back_populates="job", cascade="all, delete-orphan")


class PublishingSetting(Base):
    __tablename__ = "publishing_settings"
    __table_args__ = (
        UniqueConstraint("account_id", name="uq_publishing_settings_account_id"),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    account_id = Column(
        Integer,
        ForeignKey("instagram_accounts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    daily_post_limit = Column(Integer, nullable=False, default=2)
    first_post_time = Column(String(10), nullable=False, default="12:00")
    second_post_time = Column(String(10), nullable=False, default="19:00")
    timezone = Column(String(64), nullable=False, default="Asia/Kolkata")
    retry_limit = Column(Integer, nullable=False, default=3)
    enabled = Column(Boolean, nullable=False, default=True)

    # Relationships
    account = relationship("InstagramAccount", back_populates="setting")

    @property
    def daily_limit(self) -> int:
        return self.daily_post_limit

    @daily_limit.setter
    def daily_limit(self, value: int) -> None:
        self.daily_post_limit = value


class TemporaryStorageObject(Base):
    __tablename__ = "temporary_storage_objects"
    __table_args__ = (
        Index("ix_temp_storage_cleanup_retain", "cleanup_status", "retain_until"),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    account_id = Column(
        Integer,
        ForeignKey("instagram_accounts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    video_job_id = Column(
        Integer,
        ForeignKey("video_jobs.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    provider = Column(String(64), nullable=False, default="cloudflare_r2")
    object_key = Column(String(512), unique=True, nullable=False, index=True)
    public_url = Column(Text, nullable=True)
    size_bytes = Column(Integer, nullable=False, default=0)
    cleanup_status = Column(
        String(32),
        nullable=False,
        default=StorageCleanupStatus.ACTIVE.value,
        index=True,
    )
    retain_until = Column(DateTime(timezone=True), nullable=True)
    cleanup_attempts = Column(Integer, nullable=False, default=0)
    last_error = Column(Text, nullable=True)
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    cleaned_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    account = relationship("InstagramAccount", back_populates="storage_objects")
    job = relationship("VideoJob", back_populates="storage_objects")


class PublishingLog(Base):
    __tablename__ = "publishing_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    account_id = Column(
        Integer,
        ForeignKey("instagram_accounts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    video_job_id = Column(Integer, ForeignKey("video_jobs.id", ondelete="CASCADE"), nullable=True, index=True)
    action = Column(String(64), nullable=False)
    result = Column(String(64), nullable=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    account = relationship("InstagramAccount", back_populates="logs")
    job = relationship("VideoJob", back_populates="logs")


class AutomationState(Base):
    __tablename__ = "automation_state"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    is_running = Column(Boolean, nullable=False, default=False)
    is_paused = Column(Boolean, nullable=False, default=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
