"""Publishing Settings API endpoints."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional
from app.api.dependencies import get_db
from app.database.models import PublishingSetting
from app.core.logging import logger

router = APIRouter(prefix="/settings", tags=["Settings"])


class SettingsUpdateSchema(BaseModel):
    daily_limit: Optional[int] = Field(None, ge=1, le=10)
    first_post_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    second_post_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    timezone: Optional[str] = None
    retry_limit: Optional[int] = Field(None, ge=0, le=10)


@router.get("")
def get_settings(db: Session = Depends(get_db)):
    """Retrieve current publishing configuration."""
    setting = db.query(PublishingSetting).first()
    if not setting:
        raise HTTPException(status_code=404, detail="Settings not initialized")
    return {
        "id": setting.id,
        "daily_limit": setting.daily_limit,
        "first_post_time": setting.first_post_time,
        "second_post_time": setting.second_post_time,
        "timezone": setting.timezone,
        "retry_limit": setting.retry_limit
    }


@router.patch("")
def update_settings(payload: SettingsUpdateSchema, db: Session = Depends(get_db)):
    """Update publishing configuration."""
    setting = db.query(PublishingSetting).first()
    if not setting:
        raise HTTPException(status_code=404, detail="Settings not found")

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(setting, key, value)

    db.commit()
    db.refresh(setting)
    logger.info(f"Updated publishing settings: {update_data}")
    return {
        "message": "Settings updated successfully",
        "settings": {
            "id": setting.id,
            "daily_limit": setting.daily_limit,
            "first_post_time": setting.first_post_time,
            "second_post_time": setting.second_post_time,
            "timezone": setting.timezone,
            "retry_limit": setting.retry_limit
        }
    }
