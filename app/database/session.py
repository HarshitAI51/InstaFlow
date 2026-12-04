"""Database session management with SQLite WAL mode, FK enforcement, and safe schema upgrades."""
from sqlalchemy import create_engine, event, text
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
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _get_table_columns(conn, table_name: str) -> set[str]:
    rows = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
    return {row[1] for row in rows}


def _add_column_if_missing(conn, table_name: str, column_name: str, ddl: str) -> None:
    cols = _get_table_columns(conn, table_name)
    if cols and column_name not in cols:
        conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl}"))
        logger.info(f"Migrated {table_name}: added column {column_name}")


def _migrate_existing_sqlite_schema() -> None:
    """Safely upgrade Phase 1 SQLite tables to multi-account + R2 schema without data loss."""
    with engine.begin() as conn:
        # instagram_accounts upgrades
        _add_column_if_missing(conn, "instagram_accounts", "auth_provider", "VARCHAR(32) NOT NULL DEFAULT 'instagram'")
        _add_column_if_missing(conn, "instagram_accounts", "connection_status", "VARCHAR(32) NOT NULL DEFAULT 'CONNECTED'")
        _add_column_if_missing(conn, "instagram_accounts", "is_paused", "BOOLEAN NOT NULL DEFAULT 0")
        _add_column_if_missing(conn, "instagram_accounts", "last_error", "TEXT")
        _add_column_if_missing(conn, "instagram_accounts", "created_at", "DATETIME")
        _add_column_if_missing(conn, "instagram_accounts", "updated_at", "DATETIME")

        # import_batches upgrades
        _add_column_if_missing(conn, "import_batches", "account_id", "INTEGER")

        # video_jobs upgrades
        _add_column_if_missing(conn, "video_jobs", "locked_by", "VARCHAR(128)")
        _add_column_if_missing(conn, "video_jobs", "locked_at", "DATETIME")
        _add_column_if_missing(conn, "video_jobs", "r2_object_key", "VARCHAR(512)")
        _add_column_if_missing(conn, "video_jobs", "instagram_container_id", "VARCHAR(255)")
        _add_column_if_missing(conn, "video_jobs", "published_at", "DATETIME")

        # publishing_logs upgrades
        _add_column_if_missing(conn, "publishing_logs", "account_id", "INTEGER")

        # publishing_settings upgrades (daily_limit -> daily_post_limit, account_id, enabled)
        ps_cols = _get_table_columns(conn, "publishing_settings")
        if ps_cols:
            if "daily_post_limit" not in ps_cols:
                conn.execute(text("ALTER TABLE publishing_settings ADD COLUMN daily_post_limit INTEGER NOT NULL DEFAULT 2"))
                if "daily_limit" in ps_cols:
                    conn.execute(text("UPDATE publishing_settings SET daily_post_limit = daily_limit"))
                logger.info("Migrated publishing_settings: added daily_post_limit")
            _add_column_if_missing(conn, "publishing_settings", "account_id", "INTEGER")
            _add_column_if_missing(conn, "publishing_settings", "enabled", "BOOLEAN NOT NULL DEFAULT 1")


def init_db():
    """Create all database tables, run safe upgrades, and seed defaults."""
    logger.info("Initializing database schemas...")
    Base.metadata.create_all(bind=engine)
    _migrate_existing_sqlite_schema()

    db = SessionLocal()
    try:
        # Global default publishing setting (account_id = NULL) used as template for new accounts
        default_setting = db.query(PublishingSetting).filter(PublishingSetting.account_id.is_(None)).first()
        if not default_setting:
            existing_any = db.query(PublishingSetting).first()
            if not existing_any:
                default_setting = PublishingSetting(
                    account_id=None,
                    daily_post_limit=settings.DEFAULT_DAILY_LIMIT,
                    first_post_time=settings.DEFAULT_FIRST_POST_TIME,
                    second_post_time=settings.DEFAULT_SECOND_POST_TIME,
                    timezone=settings.DEFAULT_TIMEZONE,
                    retry_limit=settings.DEFAULT_RETRY_LIMIT,
                    enabled=True,
                )
                db.add(default_setting)
                logger.info("Seeded default global publishing settings")

        state = db.query(AutomationState).first()
        if not state:
            default_state = AutomationState(is_running=False, is_paused=False)
            db.add(default_state)
            logger.info("Seeded default automation state")

        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Error seeding initial database values: {e}")
        raise
    finally:
        db.close()
