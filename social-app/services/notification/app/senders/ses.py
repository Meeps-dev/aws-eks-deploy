"""Send transactional email through the Amazon SES v2 API."""

import asyncio
from email.header import Header
from functools import cached_property

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.senders.base import EmailMessage, EmailSender, EmailSendError, SendResult


class SesEmailSender(EmailSender):
    name = "ses"

    def __init__(self, *, region: str, sender: str, reply_to: str = "") -> None:
        self.region = region
        self.sender = sender
        self.reply_to = reply_to

    @cached_property
    def _client(self):
        return boto3.session.Session().client(
            "sesv2",
            region_name=self.region,
            config=Config(
                connect_timeout=2,
                read_timeout=2,
                retries={"total_max_attempts": 1},
            ),
        )

    async def send(self, message: EmailMessage) -> SendResult:
        # Client creation can also block while the SDK resolves credentials.
        return await asyncio.to_thread(self._send, message)

    def _send(self, message: EmailMessage) -> SendResult:
        subject = Header(message.subject, "utf-8").encode(linesep=" ")
        request = {
            "FromEmailAddress": self.sender,
            "Destination": {"ToAddresses": [message.to]},
            "Content": {
                "Simple": {
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": {
                        "Html": {"Data": message.html, "Charset": "UTF-8"},
                        "Text": {"Data": message.text, "Charset": "UTF-8"},
                    },
                },
            },
        }
        if self.reply_to:
            request["ReplyToAddresses"] = [self.reply_to]

        try:
            response = self._client.send_email(**request)
        except ClientError as exc:
            code = exc.response["Error"]["Code"]
            raise EmailSendError(f"Amazon SES rejected the email ({code})") from exc
        except BotoCoreError as exc:
            raise EmailSendError(f"Amazon SES request failed ({type(exc).__name__})") from exc

        return SendResult(ok=True, provider=self.name, message_id=response["MessageId"])
