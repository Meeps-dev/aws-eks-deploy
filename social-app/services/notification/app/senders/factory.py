"""Select the configured email sender."""

from functools import lru_cache

from app.config import get_settings
from app.senders.base import EmailSender
from app.senders.console import ConsoleEmailSender
from app.senders.ses import SesEmailSender


@lru_cache
def get_sender() -> EmailSender:
    """Build the configured sender once per process.

    Also a FastAPI dependency, so tests can override it with a fake.
    """
    settings = get_settings()

    if settings.email_provider == "ses":
        return SesEmailSender(
            region=settings.aws_region,
            sender=settings.email_from,
            reply_to=settings.email_reply_to,
        )

    return ConsoleEmailSender()
