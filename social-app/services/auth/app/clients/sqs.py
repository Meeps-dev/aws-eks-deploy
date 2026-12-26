"""SQS transport for welcome-email events."""

import asyncio
import logging
from contextlib import closing
from datetime import datetime, timezone
from uuid import uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.schemas import WelcomeEmailEvent

logger = logging.getLogger(__name__)


class SQSNotificationClient:
    def __init__(
        self, queue_url: str, region: str, *, client=None
    ) -> None:
        self.queue_url = queue_url
        self.region = region
        self._client = client

    def _send(self, body: str) -> str:
        arguments = {
            "QueueUrl": self.queue_url,
            "MessageBody": body,
        }

        if self._client is not None:
            return self._client.send_message(**arguments)["MessageId"]

        with closing(
            boto3.session.Session().client(
                "sqs",
                region_name=self.region,
                config=Config(
                    connect_timeout=3,
                    read_timeout=5,
                    retries={
                        "mode": "standard",
                        "total_max_attempts": 3,
                    },
                ),
            )
        ) as client:
            return client.send_message(**arguments)["MessageId"]

    async def send_welcome_email(
        self, *, email: str, username: str, full_name: str
    ) -> bool:
        event = WelcomeEmailEvent(
            event_type="welcome_email.v1",
            event_id=uuid4(),
            occurred_at=datetime.now(timezone.utc),
            email=email,
            username=username,
            full_name=full_name,
        )

        try:
            message_id = await asyncio.to_thread(
                self._send, event.model_dump_json()
            )
        except (BotoCoreError, ClientError) as exc:
            logger.error(
                "SQS enqueue failed: event_id=%s error=%s",
                event.event_id,
                type(exc).__name__,
            )
            return False

        logger.info(
            "SQS event published: event_id=%s message_id=%s",
            event.event_id,
            message_id,
        )
        return True