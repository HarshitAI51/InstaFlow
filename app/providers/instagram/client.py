"""
Official Meta Instagram Graph API OAuth & Graph client.

Supports both official Meta login modes:
1. "instagram" — Business Login for Instagram (graph.instagram.com)
   Scopes: instagram_business_basic, instagram_business_content_publish
2. "facebook"  — Facebook Login for Business (graph.facebook.com)
   Scopes: instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement
"""
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from urllib.parse import urlencode
import httpx

from app.core.config import settings
from app.core.exceptions import InstagramAuthError, InstagramPublishError
from app.core.logging import logger


class InstagramGraphClient:
    """HTTPX client for Meta's official Instagram Graph APIs."""

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout
        self.graph_version = settings.INSTAGRAM_GRAPH_VERSION

    @staticmethod
    def build_authorize_url(state: str = "", login_mode: Optional[str] = None) -> str:
        if not settings.INSTAGRAM_APP_ID:
            raise InstagramAuthError("INSTAGRAM_APP_ID is not configured in .env.")

        mode = (login_mode or settings.INSTAGRAM_LOGIN_MODE or "instagram").lower()
        if mode == "facebook":
            params = {
                "client_id": settings.INSTAGRAM_APP_ID,
                "redirect_uri": settings.INSTAGRAM_REDIRECT_URI,
                "scope": "instagram_basic,instagram_content_publish,pages_show_list,pages_read_engagement",
                "response_type": "code",
            }
            if state:
                params["state"] = state
            return f"https://www.facebook.com/{settings.INSTAGRAM_GRAPH_VERSION}/dialog/oauth?{urlencode(params)}"

        # Business Login for Instagram
        params = {
            "enable_fb_login": "0",
            "force_authentication": "1",
            "client_id": settings.INSTAGRAM_APP_ID,
            "redirect_uri": settings.INSTAGRAM_REDIRECT_URI,
            "response_type": "code",
            "scope": "instagram_business_basic,instagram_business_content_publish",
        }
        if state:
            params["state"] = state
        return f"https://www.instagram.com/oauth/authorize?{urlencode(params)}"

    def _base_url(self, auth_provider: str) -> str:
        if auth_provider == "facebook":
            return f"https://graph.facebook.com/{self.graph_version}"
        return f"https://graph.instagram.com/{self.graph_version}"

    def exchange_code_for_accounts(
        self,
        code: str,
        auth_provider: str = "instagram",
    ) -> List[Dict]:
        """Exchange OAuth authorization code for long-lived tokens and IG account details."""
        if not settings.INSTAGRAM_APP_ID or not settings.INSTAGRAM_APP_SECRET:
            raise InstagramAuthError("INSTAGRAM_APP_ID and INSTAGRAM_APP_SECRET must be set in .env.")

        if auth_provider == "facebook":
            return self._exchange_facebook_code(code)
        return self._exchange_instagram_code(code)

    def _exchange_instagram_code(self, code: str) -> List[Dict]:
        with httpx.Client(timeout=self.timeout) as client:
            # 1. Exchange code for short-lived token
            token_resp = client.post(
                "https://api.instagram.com/oauth/access_token",
                data={
                    "client_id": settings.INSTAGRAM_APP_ID,
                    "client_secret": settings.INSTAGRAM_APP_SECRET,
                    "grant_type": "authorization_code",
                    "redirect_uri": settings.INSTAGRAM_REDIRECT_URI,
                    "code": code,
                },
            )
            if token_resp.status_code >= 400:
                raise InstagramAuthError(f"Instagram token exchange failed: {token_resp.text}")
            short_data = token_resp.json()
            short_token = short_data.get("access_token")
            if not short_token:
                raise InstagramAuthError(f"Missing access_token in Instagram response: {short_data}")

            # 2. Exchange short-lived token for 60-day long-lived token
            long_resp = client.get(
                "https://graph.instagram.com/access_token",
                params={
                    "grant_type": "ig_exchange_token",
                    "client_secret": settings.INSTAGRAM_APP_SECRET,
                    "access_token": short_token,
                },
            )
            if long_resp.status_code >= 400:
                raise InstagramAuthError(f"Long-lived token exchange failed: {long_resp.text}")
            long_data = long_resp.json()
            access_token = long_data.get("access_token", short_token)
            expires_in = int(long_data.get("expires_in", 60 * 24 * 3600))
            expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

            # 3. Fetch profile (user_id, username)
            me_resp = client.get(
                f"https://graph.instagram.com/{self.graph_version}/me",
                params={"fields": "user_id,username,name,account_type", "access_token": access_token},
            )
            if me_resp.status_code >= 400:
                raise InstagramAuthError(f"Failed to fetch Instagram profile: {me_resp.text}")
            me_data = me_resp.json()

            ig_user_id = str(me_data.get("user_id") or me_data.get("id") or short_data.get("user_id"))
            account_name = me_data.get("username") or me_data.get("name") or f"ig_{ig_user_id}"
            return [
                {
                    "instagram_user_id": ig_user_id,
                    "account_name": account_name,
                    "access_token": access_token,
                    "token_expiry": expiry,
                    "auth_provider": "instagram",
                }
            ]

    def _exchange_facebook_code(self, code: str) -> List[Dict]:
        base = f"https://graph.facebook.com/{self.graph_version}"
        with httpx.Client(timeout=self.timeout) as client:
            short_resp = client.get(
                f"{base}/oauth/access_token",
                params={
                    "client_id": settings.INSTAGRAM_APP_ID,
                    "client_secret": settings.INSTAGRAM_APP_SECRET,
                    "redirect_uri": settings.INSTAGRAM_REDIRECT_URI,
                    "code": code,
                },
            )
            if short_resp.status_code >= 400:
                raise InstagramAuthError(f"Facebook OAuth code exchange failed: {short_resp.text}")
            short_token = short_resp.json().get("access_token")
            if not short_token:
                raise InstagramAuthError("Facebook OAuth response missing access_token.")

            long_resp = client.get(
                f"{base}/oauth/access_token",
                params={
                    "grant_type": "fb_exchange_token",
                    "client_id": settings.INSTAGRAM_APP_ID,
                    "client_secret": settings.INSTAGRAM_APP_SECRET,
                    "fb_exchange_token": short_token,
                },
            )
            long_data = long_resp.json() if long_resp.status_code < 400 else {}
            user_token = long_data.get("access_token", short_token)
            expires_in = int(long_data.get("expires_in", 60 * 24 * 3600))
            expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

            pages_resp = client.get(
                f"{base}/me/accounts",
                params={
                    "fields": "id,name,access_token,instagram_business_account{id,username,name}",
                    "access_token": user_token,
                },
            )
            if pages_resp.status_code >= 400:
                raise InstagramAuthError(f"Failed to list linked Instagram Business accounts: {pages_resp.text}")

            results: List[Dict] = []
            for page in pages_resp.json().get("data", []):
                ig = page.get("instagram_business_account")
                if not ig:
                    continue
                ig_id = str(ig["id"])
                name = ig.get("username") or ig.get("name") or page.get("name") or f"ig_{ig_id}"
                results.append(
                    {
                        "instagram_user_id": ig_id,
                        "account_name": name,
                        "access_token": user_token,
                        "token_expiry": expiry,
                        "auth_provider": "facebook",
                    }
                )
            if not results:
                raise InstagramAuthError(
                    "No Instagram Professional (Business/Creator) account linked to your Facebook Pages was found."
                )
            return results

    def refresh_instagram_token(self, access_token: str) -> Dict:
        """Refresh a Business Login for Instagram long-lived token before 60-day expiry."""
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(
                "https://graph.instagram.com/refresh_access_token",
                params={
                    "grant_type": "ig_refresh_token",
                    "access_token": access_token,
                },
            )
            if resp.status_code >= 400:
                self._raise_for_meta_error(resp, default_exc="auth")
            data = resp.json()
            expires_in = int(data.get("expires_in", 60 * 24 * 3600))
            return {
                "access_token": data["access_token"],
                "token_expiry": datetime.now(timezone.utc) + timedelta(seconds=expires_in),
            }

    def get_content_publishing_limit(
        self,
        ig_user_id: str,
        access_token: str,
        auth_provider: str = "instagram",
    ) -> Dict:
        base = self._base_url(auth_provider)
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(
                f"{base}/{ig_user_id}/content_publishing_limit",
                params={"fields": "quota_usage,config", "access_token": access_token},
            )
            if resp.status_code >= 400:
                self._raise_for_meta_error(resp, default_exc="auth")
            data = resp.json().get("data", [])
            return data[0] if data else {}

    def create_reel_container(
        self,
        ig_user_id: str,
        access_token: str,
        video_url: str,
        caption: str,
        auth_provider: str = "instagram",
        share_to_feed: bool = True,
    ) -> str:
        """Step 1: POST /{ig-user-id}/media with media_type=REELS."""
        base = self._base_url(auth_provider)
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                f"{base}/{ig_user_id}/media",
                data={
                    "media_type": "REELS",
                    "video_url": video_url,
                    "caption": caption,
                    "share_to_feed": "true" if share_to_feed else "false",
                    "access_token": access_token,
                },
            )
            if resp.status_code >= 400:
                self._raise_for_meta_error(resp, default_exc="publish")
            container_id = resp.json().get("id")
            if not container_id:
                raise InstagramPublishError(f"Meta did not return container id: {resp.text}")
            return str(container_id)

    def get_container_status(
        self,
        container_id: str,
        access_token: str,
        auth_provider: str = "instagram",
    ) -> Dict:
        """Step 2: GET /{container-id}?fields=status_code,status"""
        base = self._base_url(auth_provider)
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(
                f"{base}/{container_id}",
                params={
                    "fields": "status_code,status",
                    "access_token": access_token,
                },
            )
            if resp.status_code >= 400:
                self._raise_for_meta_error(resp, default_exc="publish")
            return resp.json()

    def publish_container(
        self,
        ig_user_id: str,
        container_id: str,
        access_token: str,
        auth_provider: str = "instagram",
    ) -> str:
        """Step 3: POST /{ig-user-id}/media_publish?creation_id={container_id}"""
        base = self._base_url(auth_provider)
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    f"{base}/{ig_user_id}/media_publish",
                    data={
                        "creation_id": container_id,
                        "access_token": access_token,
                    },
                )
                if resp.status_code >= 400:
                    self._raise_for_meta_error(resp, default_exc="publish")
                media_id = resp.json().get("id")
                if not media_id:
                    raise InstagramPublishError(
                        f"Missing media id in publish response: {resp.text}",
                        uncertain=True,
                    )
                return str(media_id)
        except httpx.TimeoutException as exc:
            # Timeout on media_publish may have succeeded server-side; mark UNCERTAIN!
            raise InstagramPublishError(
                f"Timeout waiting for media_publish response: {exc}",
                uncertain=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise InstagramPublishError(
                f"Network error during media_publish: {exc}",
                uncertain=True,
            ) from exc

    def verify_media_exists(
        self,
        media_id: str,
        access_token: str,
        auth_provider: str = "instagram",
    ) -> Dict:
        """Confirm published media ID exists on Instagram."""
        base = self._base_url(auth_provider)
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(
                f"{base}/{media_id}",
                params={"fields": "id,media_type,permalink,timestamp", "access_token": access_token},
            )
            if resp.status_code >= 400:
                self._raise_for_meta_error(resp, default_exc="publish")
            return resp.json()

    @staticmethod
    def _raise_for_meta_error(resp: httpx.Response, default_exc: str = "publish") -> None:
        try:
            err = resp.json().get("error", {})
        except Exception:
            err = {"message": resp.text}

        code = err.get("code")
        subcode = err.get("error_subcode")
        message = err.get("message", resp.text)

        # Code 190 = Invalid/Expired/Revoked OAuth access token; Code 10/200 = permission error
        if resp.status_code == 401 or code in (190, 102) or default_exc == "auth":
            raise InstagramAuthError(f"Meta OAuth error (code={code}, subcode={subcode}): {message}")

        # Code 4 / 17 / 32 / 613 = rate limit
        if code in (4, 17, 32, 613):
            raise InstagramPublishError(f"Meta API rate limit reached (code={code}): {message}")

        raise InstagramPublishError(f"Meta API error (code={code}, subcode={subcode}): {message}")
