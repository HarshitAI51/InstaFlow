"""Multi-account Publishing Settings and R2 config status endpoints."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.core.config import settings as app_config
from app.core.logging import logger
from app.database.models import InstagramAccount, PublishingSetting
from app.services.queue_service import QueueService, get_or_create_account_setting

router = APIRouter(prefix="/settings", tags=["Settings"])


class SettingsUpdateSchema(BaseModel):
    daily_limit: Optional[int] = Field(None, ge=1, le=25)
    daily_post_limit: Optional[int] = Field(None, ge=1, le=25)
    first_post_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    second_post_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    timezone: Optional[str] = None
    retry_limit: Optional[int] = Field(None, ge=0, le=10)
    enabled: Optional[bool] = None
    reschedule_pending: bool = True


def _serialize_setting(setting: PublishingSetting) -> dict:
    return {
        "id": setting.id,
        "account_id": setting.account_id,
        "daily_limit": setting.daily_post_limit,
        "daily_post_limit": setting.daily_post_limit,
        "first_post_time": setting.first_post_time,
        "second_post_time": setting.second_post_time,
        "timezone": setting.timezone,
        "retry_limit": setting.retry_limit,
        "enabled": setting.enabled,
        "r2_configured": app_config.is_r2_configured,
        "r2_bucket_name": app_config.CLOUDFLARE_BUCKET_NAME or None,
    }


@router.get("")
def get_settings(
    account_id: Optional[int] = Query(None, description="Fetch settings for specific account, or global default"),
    db: Session = Depends(get_db),
):
    """Retrieve global default or account-specific publishing configuration."""
    if account_id is not None:
        acc = db.query(InstagramAccount).filter(InstagramAccount.id == account_id).first()
        if not acc:
            raise HTTPException(status_code=404, detail="Instagram account not found")
        setting = get_or_create_account_setting(db, account_id)
        return _serialize_setting(setting)

    setting = db.query(PublishingSetting).filter(PublishingSetting.account_id.is_(None)).first()
    if not setting:
        setting = db.query(PublishingSetting).first()
    if not setting:
        raise HTTPException(status_code=404, detail="Settings not initialized")
    return _serialize_setting(setting)


@router.patch("")
def update_settings(
    payload: SettingsUpdateSchema,
    account_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    """Update global defaults or an Instagram account's independent schedule configuration."""
    if account_id is not None:
        acc = db.query(InstagramAccount).filter(InstagramAccount.id == account_id).first()
        if not acc:
            raise HTTPException(status_code=404, detail="Instagram account not found")
        setting = get_or_create_account_setting(db, account_id)
    else:
        setting = db.query(PublishingSetting).filter(PublishingSetting.account_id.is_(None)).first()
        if not setting:
            setting = db.query(PublishingSetting).first()
    if not setting:
        raise HTTPException(status_code=404, detail="Settings not found")

    update_data = payload.model_dump(exclude_unset=True)
    reschedule = update_data.pop("reschedule_pending", True)
    if "daily_limit" in update_data and "daily_post_limit" not in update_data:
        update_data["daily_post_limit"] = update_data.pop("daily_limit")
    else:
        update_data.pop("daily_limit", None)

    for key, value in update_data.items():
        setattr(setting, key, value)

    db.commit()
    db.refresh(setting)

    rescheduled = 0
    if account_id is not None and reschedule:
        rescheduled = QueueService().reschedule_account_queue(db, account_id)

    logger.info(f"Updated publishing settings (account_id={account_id}): {update_data}")
    return {
        "message": "Settings updated successfully",
        "rescheduled_jobs": rescheduled,
        "settings": _serialize_setting(setting),
    }
