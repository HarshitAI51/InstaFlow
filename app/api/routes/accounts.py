"""Instagram accounts management endpoints."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.dependencies import get_db
from app.database.models import InstagramAccount
from app.core.config import settings
from app.core.logging import logger

router = APIRouter(prefix="/accounts", tags=["Instagram Accounts"])


@router.get("/status")
def get_accounts_status(db: Session = Depends(get_db)):
    """Check connection status of Instagram accounts."""
    accounts = db.query(InstagramAccount).all()
    has_credentials = bool(settings.INSTAGRAM_APP_ID and settings.INSTAGRAM_APP_SECRET)

    return {
        "connected": len(accounts) > 0,
        "has_credentials": has_credentials,
        "accounts": [
            {
                "id": acc.id,
                "instagram_user_id": acc.instagram_user_id,
                "account_name": acc.account_name,
                "token_expiry": acc.token_expiry.isoformat() if acc.token_expiry else None,
                "connected_at": acc.connected_at.isoformat() if acc.connected_at else None
            }
            for acc in accounts
        ]
    }


@router.get("/connect")
def connect_instagram():
    """Generate Instagram OAuth URL for account connection."""
    if not settings.INSTAGRAM_APP_ID:
        return {
            "status": "unconfigured",
            "message": "Meta App ID not configured in .env",
            "auth_url": None
        }
    auth_url = (
        f"https://www.facebook.com/v19.0/dialog/oauth?"
        f"client_id={settings.INSTAGRAM_APP_ID}"
        f"&redirect_uri={settings.INSTAGRAM_REDIRECT_URI}"
        f"&scope=instagram_basic,instagram_content_publish,pages_show_list"
        f"&response_type=code"
    )
    return {
        "status": "ready",
        "auth_url": auth_url
    }


@router.delete("/{account_id}")
def disconnect_account(account_id: int, db: Session = Depends(get_db)):
    """Disconnect an Instagram account."""
    acc = db.query(InstagramAccount).filter(InstagramAccount.id == account_id).first()
    if not acc:
        raise HTTPException(status_code=404, detail="Account not found")

    db.delete(acc)
    db.commit()
    logger.info(f"Disconnected Instagram account {account_id}")
    return {"message": "Account disconnected successfully"}
