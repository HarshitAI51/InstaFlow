"""SQLAlchemy models for InstaFlow."""
from datetime import datetime
from enum import Enum
from typing import Optional
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class JobStatus(str, Enum):
    PENDING = "PENDING"
    PREPARING = "PREPARING"
    READY = "READY"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class VideoJob(Base):
    __tablename__ = "video_jobs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    batch_id = Column(Integer, ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True, index=True)
    account_id = Column(Integer, ForeignKey("instagram_accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    filename = Column(String(512), nullable=False)
    source = Column(String(64), nullable=False, default="local")  # "local" or "drive"
    source_reference = Column(Text, nullable=True)  # absolute path or drive ID
    caption = Column(Text, nullable=False)
    hashtags = Column(Text, nullable=True)
    sequence_number = Column(Integer, nullable=False, default=0, index=True)
    scheduled_at = Column(DateTime(timezone=True), nullable=True, index=True)
    status = Column(String(32), nullable=False, default=JobStatus.PENDING.value, index=True)
    retry_count = Column(Integer, nullable=False, default=0)
    instagram_media_id = Column(String(255), nullable=True)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    batch = relationship("ImportBatch", back_populates="jobs")
    account = relationship("InstagramAccount", back_populates="jobs")
    logs = relationship("PublishingLog", back_populates="job", cascade="all, delete-orphan")


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    filename = Column(String(255), nullable=False)
    total_rows = Column(Integer, nullable=False, default=0)
    successful_rows = Column(Integer, nullable=False, default=0)
    failed_rows = Column(Integer, nullable=False, default=0)
    imported_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    jobs = relationship("VideoJob", back_populates="batch")


class InstagramAccount(Base):
    __tablename__ = "instagram_accounts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    instagram_user_id = Column(String(255), unique=True, nullable=False, index=True)
    account_name = Column(String(255), nullable=False)
    token_reference = Column(Text, nullable=True)
    token_expiry = Column(DateTime(timezone=True), nullable=True)
    connected_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    jobs = relationship("VideoJob", back_populates="account")


class PublishingSetting(Base):
    __tablename__ = "publishing_settings"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    daily_limit = Column(Integer, nullable=False, default=2)
    first_post_time = Column(String(10), nullable=False, default="12:00")
    second_post_time = Column(String(10), nullable=False, default="19:00")
    timezone = Column(String(64), nullable=False, default="Asia/Kolkata")
    retry_limit = Column(Integer, nullable=False, default=3)


class PublishingLog(Base):
    __tablename__ = "publishing_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    video_job_id = Column(Integer, ForeignKey("video_jobs.id", ondelete="CASCADE"), nullable=True, index=True)
    action = Column(String(64), nullable=False)
    result = Column(String(64), nullable=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    job = relationship("VideoJob", back_populates="logs")


class AutomationState(Base):
    __tablename__ = "automation_state"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    is_running = Column(Boolean, nullable=False, default=False)
    is_paused = Column(Boolean, nullable=False, default=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
