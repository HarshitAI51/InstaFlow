"""Database session management with SQLite WAL mode and foreign key enforcement."""
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from app.core.config import settings
from app.core.logging import logger
from app.database.models import Base, PublishingSetting, AutomationState


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Enable SQLite WAL mode and Foreign Keys for safety and concurrency."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Create all database tables and seed default settings if not present."""
    logger.info("Initializing database schemas...")
    Base.metadata.create_all(bind=engine)

    # Seed default publishing settings & automation state
    db = SessionLocal()
    try:
        current_settings = db.query(PublishingSetting).first()
        if not current_settings:
            default_setting = PublishingSetting(
                daily_limit=settings.DEFAULT_DAILY_LIMIT,
                first_post_time=settings.DEFAULT_FIRST_POST_TIME,
                second_post_time=settings.DEFAULT_SECOND_POST_TIME,
                timezone=settings.DEFAULT_TIMEZONE,
                retry_limit=settings.DEFAULT_RETRY_LIMIT
            )
            db.add(default_setting)
            logger.info("Seeded default publishing settings")

        state = db.query(AutomationState).first()
        if not state:
            default_state = AutomationState(
                is_running=False,
                is_paused=False
            )
            db.add(default_state)
            logger.info("Seeded default automation state")

        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Error seeding initial database values: {e}")
        raise
    finally:
        db.close()
