"""Multi-account Instagram connection, OAuth callback, and per-account controls."""
import secrets
from typing import Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.core.config import settings
from app.core.exceptions import InstagramAuthError
from app.core.logging import logger
from app.core.security import decrypt_token, encrypt_token
from app.database.models import (
    AccountConnectionStatus,
    InstagramAccount,
    JobStatus,
    PublishingLog,
    VideoJob,
)
from app.providers.instagram.client import InstagramGraphClient
from app.services.queue_service import get_or_create_account_setting

router = APIRouter(prefix="/accounts", tags=["Instagram Accounts"])

# Ephemeral in-memory OAuth CSRF state -> login_mode mapping
_OAUTH_STATES: Dict[str, str] = {}


class ManualTokenConnectRequest(BaseModel):
    access_token: str
    auth_provider: str = "instagram"  # "instagram" or "facebook"
    instagram_user_id: Optional[str] = None


@router.get("/status")
def get_accounts_status(db: Session = Depends(get_db)):
    """List all connected Instagram accounts with independent queue counts and health."""
    accounts = db.query(InstagramAccount).order_by(InstagramAccount.created_at.asc()).all()
    has_credentials = bool(settings.INSTAGRAM_APP_ID and settings.INSTAGRAM_APP_SECRET)

    account_list = []
    for acc in accounts:
        setting = get_or_create_account_setting(db, acc.id)
        pending_count = (
            db.query(VideoJob)
            .filter(VideoJob.account_id == acc.id)
            .filter(VideoJob.status.in_([JobStatus.PENDING.value, JobStatus.PREPARING.value, JobStatus.UPLOADING.value, JobStatus.PROCESSING.value, JobStatus.READY.value]))
            .count()
        )
        published_count = (
            db.query(VideoJob)
            .filter(VideoJob.account_id == acc.id)
            .filter(VideoJob.status == JobStatus.PUBLISHED.value)
            .count()
        )
        failed_count = (
            db.query(VideoJob)
            .filter(VideoJob.account_id == acc.id)
            .filter(VideoJob.status.in_([JobStatus.FAILED.value, JobStatus.UNCERTAIN.value]))
            .count()
        )
        account_list.append(
            {
                "id": acc.id,
                "instagram_user_id": acc.instagram_user_id,
                "account_name": acc.account_name,
                "auth_provider": acc.auth_provider,
                "connection_status": acc.connection_status,
                "is_paused": acc.is_paused,
                "last_error": acc.last_error,
                "token_expiry": acc.token_expiry.isoformat() if acc.token_expiry else None,
                "connected_at": acc.connected_at.isoformat() if acc.connected_at else None,
                "settings": {
                    "daily_post_limit": setting.daily_post_limit,
                    "first_post_time": setting.first_post_time,
                    "second_post_time": setting.second_post_time,
                    "timezone": setting.timezone,
                    "retry_limit": setting.retry_limit,
                    "enabled": setting.enabled,
                },
                "stats": {
                    "pending": pending_count,
                    "published": published_count,
                    "failed": failed_count,
                },
            }
        )

    return {
        "connected": any(a["connection_status"] == AccountConnectionStatus.CONNECTED.value for a in account_list),
        "total_accounts": len(account_list),
        "has_credentials": has_credentials,
        "login_mode": settings.INSTAGRAM_LOGIN_MODE,
        "accounts": account_list,
    }


@router.get("/connect")
def connect_instagram(login_mode: Optional[str] = Query(None, pattern="^(instagram|facebook)$")):
    """Generate official Meta OAuth authorization URL for connecting an Instagram account."""
    if not settings.INSTAGRAM_APP_ID:
        return {
            "status": "unconfigured",
            "message": "INSTAGRAM_APP_ID not configured in .env",
            "auth_url": None,
        }

    mode = (login_mode or settings.INSTAGRAM_LOGIN_MODE or "instagram").lower()
    state = secrets.token_urlsafe(24)
    _OAUTH_STATES[state] = mode
    auth_url = InstagramGraphClient.build_authorize_url(state=state, login_mode=mode)
    return {
        "status": "ready",
        "login_mode": mode,
        "auth_url": auth_url,
    }


@router.get("/callback")
def instagram_oauth_callback(
    code: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    error: Optional[str] = Query(None),
    error_description: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Handle Meta OAuth callback, encrypt token, and upsert InstagramAccount(s)."""
    if error:
        raise HTTPException(status_code=400, detail=error_description or error)
    if not code:
        raise HTTPException(status_code=400, detail="Missing OAuth authorization code.")

    auth_provider = _OAUTH_STATES.pop(state, settings.INSTAGRAM_LOGIN_MODE or "instagram")
    client = InstagramGraphClient()
    discovered = client.exchange_code_for_accounts(code=code, auth_provider=auth_provider)

    saved_ids = []
    for item in discovered:
        acc = _upsert_account(db, item)
        saved_ids.append(acc.id)

    db.commit()
    logger.info(f"Connected {len(saved_ids)} Instagram account(s) via {auth_provider} OAuth.")
    return RedirectResponse(url="/integrations?ig_connected=1", status_code=302)


@router.post("/connect-token")
def connect_with_verified_token(payload: ManualTokenConnectRequest, db: Session = Depends(get_db)):
    """
    Connect an Instagram Professional account using an existing Meta Graph API access token
    by verifying the token directly against Meta's live Graph API (never mocked).
    """
    token = payload.access_token.strip()
    if not token:
        raise HTTPException(status_code=400, detail="Access token is required.")

    import httpx

    provider = payload.auth_provider.lower()
    if provider not in ("instagram", "facebook"):
        raise HTTPException(status_code=400, detail="auth_provider must be 'instagram' or 'facebook'.")

    with httpx.Client(timeout=20.0) as http:
        if provider == "instagram":
            resp = http.get(
                f"https://graph.instagram.com/{settings.INSTAGRAM_GRAPH_VERSION}/me",
                params={"fields": "user_id,username,name,account_type", "access_token": token},
            )
            if resp.status_code >= 400:
                raise InstagramAuthError(f"Meta rejected token: {resp.text}")
            data = resp.json()
            ig_id = str(data.get("user_id") or data.get("id"))
            name = data.get("username") or data.get("name") or f"ig_{ig_id}"
            acc = _upsert_account(
                db,
                {
                    "instagram_user_id": ig_id,
                    "account_name": name,
                    "access_token": token,
                    "token_expiry": None,
                    "auth_provider": "instagram",
                },
            )
            db.commit()
            return {"message": f"Connected @{acc.account_name}", "account_id": acc.id}

        # Facebook Login token -> inspect linked IG business accounts or target IG ID
        if payload.instagram_user_id:
            resp = http.get(
                f"https://graph.facebook.com/{settings.INSTAGRAM_GRAPH_VERSION}/{payload.instagram_user_id}",
                params={"fields": "id,username,name", "access_token": token},
            )
            if resp.status_code >= 400:
                raise InstagramAuthError(f"Meta rejected token or IG user ID: {resp.text}")
            data = resp.json()
            acc = _upsert_account(
                db,
                {
                    "instagram_user_id": str(data["id"]),
                    "account_name": data.get("username") or data.get("name") or str(data["id"]),
                    "access_token": token,
                    "token_expiry": None,
                    "auth_provider": "facebook",
                },
            )
            db.commit()
            return {"message": f"Connected @{acc.account_name}", "account_id": acc.id}

        pages_resp = http.get(
            f"https://graph.facebook.com/{settings.INSTAGRAM_GRAPH_VERSION}/me/accounts",
            params={
                "fields": "id,name,instagram_business_account{id,username,name}",
                "access_token": token,
            },
        )
        if pages_resp.status_code >= 400:
            raise InstagramAuthError(f"Meta rejected Facebook token: {pages_resp.text}")
        connected = []
        for page in pages_resp.json().get("data", []):
            ig = page.get("instagram_business_account")
            if not ig:
                continue
            acc = _upsert_account(
                db,
                {
                    "instagram_user_id": str(ig["id"]),
                    "account_name": ig.get("username") or ig.get("name") or page.get("name"),
                    "access_token": token,
                    "token_expiry": None,
                    "auth_provider": "facebook",
                },
            )
            connected.append(acc.id)
        if not connected:
            raise HTTPException(
                status_code=400,
                detail="No linked Instagram Business/Creator account found on this Facebook token.",
            )
        db.commit()
        return {"message": f"Connected {len(connected)} Instagram account(s)", "account_ids": connected}


def _upsert_account(db: Session, item: Dict) -> InstagramAccount:
    encrypted = encrypt_token(item["access_token"])
    acc = (
        db.query(InstagramAccount)
        .filter(InstagramAccount.instagram_user_id == item["instagram_user_id"])
        .first()
    )
    if acc:
        acc.account_name = item["account_name"]
        acc.auth_provider = item["auth_provider"]
        acc.token_reference = encrypted
        acc.token_expiry = item.get("token_expiry")
        acc.connection_status = AccountConnectionStatus.CONNECTED.value
        acc.last_error = None
    else:
        acc = InstagramAccount(
            instagram_user_id=item["instagram_user_id"],
            account_name=item["account_name"],
            auth_provider=item["auth_provider"],
            token_reference=encrypted,
            token_expiry=item.get("token_expiry"),
            connection_status=AccountConnectionStatus.CONNECTED.value,
        )
        db.add(acc)
        db.flush()

    get_or_create_account_setting(db, acc.id)
    db.add(
        PublishingLog(
            account_id=acc.id,
            action="ACCOUNT_CONNECTED",
            result="SUCCESS",
            error_message=f"Connected @{acc.account_name} ({acc.auth_provider})",
        )
    )
    return acc


@router.post("/{account_id}/pause")
def pause_account(account_id: int, db: Session = Depends(get_db)):
    acc = db.query(InstagramAccount).filter(InstagramAccount.id == account_id).first()
    if not acc:
        raise HTTPException(status_code=404, detail="Account not found")
    acc.is_paused = True
    db.add(PublishingLog(account_id=acc.id, action="ACCOUNT_PAUSE", result="SUCCESS"))
    db.commit()
    return {"message": f"Paused @{acc.account_name}", "account_id": acc.id, "is_paused": True}


@router.post("/{account_id}/resume")
def resume_account(account_id: int, db: Session = Depends(get_db)):
    acc = db.query(InstagramAccount).filter(InstagramAccount.id == account_id).first()
    if not acc:
        raise HTTPException(status_code=404, detail="Account not found")
    acc.is_paused = False
    db.add(PublishingLog(account_id=acc.id, action="ACCOUNT_RESUME", result="SUCCESS"))
    db.commit()
    return {"message": f"Resumed @{acc.account_name}", "account_id": acc.id, "is_paused": False}


@router.post("/{account_id}/refresh")
def refresh_account_token(account_id: int, db: Session = Depends(get_db)):
    acc = db.query(InstagramAccount).filter(InstagramAccount.id == account_id).first()
    if not acc or not acc.token_reference:
        raise HTTPException(status_code=404, detail="Connected account token not found")

    plain = decrypt_token(acc.token_reference)
    client = InstagramGraphClient()
    if acc.auth_provider == "instagram":
        refreshed = client.refresh_instagram_token(plain)
        acc.token_reference = encrypt_token(refreshed["access_token"])
        acc.token_expiry = refreshed["token_expiry"]
        acc.connection_status = AccountConnectionStatus.CONNECTED.value
        acc.last_error = None
        db.add(PublishingLog(account_id=acc.id, action="TOKEN_REFRESH", result="SUCCESS"))
        db.commit()
        return {
            "message": f"Refreshed token for @{acc.account_name}",
            "token_expiry": acc.token_expiry.isoformat(),
        }

    # Verify Facebook token health via content_publishing_limit
    quota = client.get_content_publishing_limit(acc.instagram_user_id, plain, auth_provider="facebook")
    acc.connection_status = AccountConnectionStatus.CONNECTED.value
    acc.last_error = None
    db.commit()
    return {"message": f"Verified token health for @{acc.account_name}", "publishing_quota": quota}


@router.delete("/{account_id}")
def disconnect_account(account_id: int, db: Session = Depends(get_db)):
    """Disconnect and remove an Instagram account and its queued jobs."""
    acc = db.query(InstagramAccount).filter(InstagramAccount.id == account_id).first()
    if not acc:
        raise HTTPException(status_code=404, detail="Account not found")

    db.delete(acc)
    db.commit()
    logger.info(f"Disconnected Instagram account {account_id}")
    return {"message": "Account disconnected successfully"}
