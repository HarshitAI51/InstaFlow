"""Core configuration module for InstaFlow."""
from pathlib import Path
from typing import List, Union
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Base directory: root of the project
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    APP_NAME: str = "InstaFlow"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8000
    HOST: str = "127.0.0.1"
    CORS_ORIGINS: Union[str, List[str]] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ]
    APP_SECRET_KEY: str = ""

    # Database
    DATABASE_URL: str = f"sqlite:///{DATA_DIR / 'instaflow.db'}"

    # Publishing defaults
    DEFAULT_DAILY_LIMIT: int = 2
    DEFAULT_FIRST_POST_TIME: str = "12:00"
    DEFAULT_SECOND_POST_TIME: str = "19:00"
    DEFAULT_TIMEZONE: str = "Asia/Kolkata"
    DEFAULT_RETRY_LIMIT: int = 3
    MISSED_JOB_GRACE_MINUTES: int = 15

    # FFmpeg / FFprobe binaries
    FFMPEG_PATH: str = "ffmpeg"
    FFPROBE_PATH: str = "ffprobe"

    # Cloudflare R2 (primary naming)
    CLOUDFLARE_ACCOUNT_ID: str = ""
    CLOUDFLARE_ACCESS_KEY_ID: str = ""
    CLOUDFLARE_SECRET_ACCESS_KEY: str = ""
    CLOUDFLARE_BUCKET_NAME: str = ""
    CLOUDFLARE_PUBLIC_BASE_URL: str = ""

    # Legacy R2_* aliases for backward compatibility
    R2_ACCOUNT_ID: str = ""
    R2_ACCESS_KEY_ID: str = ""
    R2_SECRET_ACCESS_KEY: str = ""
    R2_BUCKET_NAME: str = ""
    R2_PUBLIC_DOMAIN: str = ""

    # Temporary R2 Retention Policies
    R2_FAILED_RETENTION_HOURS: int = 24
    R2_UNCERTAIN_RETENTION_HOURS: int = 72
    R2_TEMP_PREFIX: str = "instaflow-temp"

    # Meta / Instagram Graph API
    INSTAGRAM_LOGIN_MODE: str = "instagram"  # "instagram" or "facebook"
    INSTAGRAM_APP_ID: str = ""
    INSTAGRAM_APP_SECRET: str = ""
    INSTAGRAM_REDIRECT_URI: str = "http://localhost:8000/api/accounts/callback"
    INSTAGRAM_GRAPH_VERSION: str = "v22.0"

    # Google Drive OAuth (optional)
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/drive/callback"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @model_validator(mode="after")
    def coalesce_cloudflare_env(self):
        """Support both CLOUDFLARE_* and legacy R2_* environment variables."""
        if not self.CLOUDFLARE_ACCOUNT_ID and self.R2_ACCOUNT_ID:
            self.CLOUDFLARE_ACCOUNT_ID = self.R2_ACCOUNT_ID
        if not self.CLOUDFLARE_ACCESS_KEY_ID and self.R2_ACCESS_KEY_ID:
            self.CLOUDFLARE_ACCESS_KEY_ID = self.R2_ACCESS_KEY_ID
        if not self.CLOUDFLARE_SECRET_ACCESS_KEY and self.R2_SECRET_ACCESS_KEY:
            self.CLOUDFLARE_SECRET_ACCESS_KEY = self.R2_SECRET_ACCESS_KEY
        if not self.CLOUDFLARE_BUCKET_NAME and self.R2_BUCKET_NAME:
            self.CLOUDFLARE_BUCKET_NAME = self.R2_BUCKET_NAME
        if not self.CLOUDFLARE_PUBLIC_BASE_URL and self.R2_PUBLIC_DOMAIN:
            self.CLOUDFLARE_PUBLIC_BASE_URL = self.R2_PUBLIC_DOMAIN
        return self

    @property
    def is_r2_configured(self) -> bool:
        return bool(
            self.CLOUDFLARE_ACCOUNT_ID
            and self.CLOUDFLARE_ACCESS_KEY_ID
            and self.CLOUDFLARE_SECRET_ACCESS_KEY
            and self.CLOUDFLARE_BUCKET_NAME
            and self.CLOUDFLARE_PUBLIC_BASE_URL
        )


settings = Settings()
