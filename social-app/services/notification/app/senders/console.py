"""Local development backend that logs the email."""

import logging
import uuid

from app.senders.base import EmailMessage, EmailSender, SendResult

logger = logging.getLogger(__name__)


class ConsoleEmailSender(EmailSender):
    name = "console"

    async def send(self, message: EmailMessage) -> SendResult:
        message_id = f"console-{uuid.uuid4()}"
        logger.info(
            "\n%s\nEMAIL (not actually sent)\nTo:      %s\nSubject: %s\n%s\n%s\n%s",
            "=" * 68,
            message.to,
            message.subject,
            "-" * 68,
            message.text,
            "=" * 68,
        )
        return SendResult(ok=True, provider=self.name, message_id=message_id)
