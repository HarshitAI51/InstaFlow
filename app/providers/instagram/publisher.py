"""High-level Meta Reels container polling and publishing workflow."""
import time
from typing import Dict
from app.core.exceptions import InstagramPublishError
from app.core.logging import logger
from app.providers.instagram.client import InstagramGraphClient


class InstagramPublisher:
    """Executes Meta's 3-step asynchronous Reel publishing workflow."""

    def __init__(self, client: InstagramGraphClient | None = None):
        self.client = client or InstagramGraphClient()

    def wait_for_container_ready(
        self,
        container_id: str,
        access_token: str,
        auth_provider: str = "instagram",
        poll_interval_sec: int = 10,
        max_wait_sec: int = 300,
    ) -> Dict:
        """Poll GET /{container-id} until status_code is FINISHED (or PUBLISHED)."""
        deadline = time.monotonic() + max_wait_sec
        while time.monotonic() < deadline:
            status_data = self.client.get_container_status(
                container_id=container_id,
                access_token=access_token,
                auth_provider=auth_provider,
            )
            code = (status_data.get("status_code") or "").upper()
            logger.info(f"Container {container_id} status_code={code}")

            if code in ("FINISHED", "PUBLISHED"):
                return status_data
            if code in ("ERROR", "EXPIRED"):
                raise InstagramPublishError(
                    f"Meta container processing failed ({code}): {status_data.get('status') or status_data}"
                )

            time.sleep(poll_interval_sec)

        raise InstagramPublishError(
            f"Timed out waiting for Meta to finish processing container {container_id}.",
            uncertain=True,
        )
