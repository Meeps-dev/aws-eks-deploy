"""HTTP client for the notification service.

Design rule: notifying is *best effort*. A signup must never fail because the
notification service is slow, down, or returning errors — the user is already
persisted at that point. Every failure is logged and swallowed.
"""

import logging
from typing import Protocol

import httpx

from app.clients.sqs import SQSNotificationClient
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

WELCOME_PATH = "/api/v1/notifications/welcome"


class NotificationTransport(Protocol):
    async def send_welcome_email(
        self, *, email: str, username: str, full_name: str
    ) -> bool: ...


class NotificationClient:
    def __init__(self, base_url: str | None = None, timeout: float | None = None) -> None:
        self.base_url = (base_url or settings.notification_service_url).rstrip("/")
        self.timeout = timeout or settings.notification_timeout_seconds

    async def send_welcome_email(self, *, email: str, username: str, full_name: str) -> bool:
        """POST a welcome-email request. Returns True if it was accepted."""
        url = f"{self.base_url}{WELCOME_PATH}"
        payload = {"email": email, "username": username, "full_name": full_name}
        try:
            # trust_env=False: this is internal service-to-service traffic, so it
            # must ignore any HTTP_PROXY / ALL_PROXY in the environment. Routing
            # an internal call through an egress proxy is always a bug.
            async with httpx.AsyncClient(timeout=self.timeout, trust_env=False) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error(
                "welcome email rejected by notification-service (status=%s) for %s",
                exc.response.status_code,
                email,
            )
            return False
        except httpx.HTTPError as exc:
            logger.error("notification-service unreachable for %s: %s", email, exc)
            return False

        logger.info("welcome email accepted for %s", email)
        return True


def get_notification_client() -> NotificationTransport:
    config = get_settings()

    if config.notification_mode == "sqs":
        assert config.sqs_queue_url is not None

        return SQSNotificationClient(
            queue_url=config.sqs_queue_url,
            region=config.aws_region,
        )

    return NotificationClient()
