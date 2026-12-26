"""SQS consumer for notification events."""

import asyncio
import logging

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError

from app.schemas import WelcomeEmailEvent
from app.senders.base import EmailSender
from app.templates import welcome_email

logger = logging.getLogger(__name__)


class SQSConsumer:
    def __init__(
        self,
        queue_url: str,
        region: str,
        sender: EmailSender,
        *,
        client=None,
    ) -> None:
        self.queue_url = queue_url
        self.region = region
        self.sender = sender
        self._client = client
        self._owns_client = client is None

    def _get_client(self):
        if self._client is None:
            self._client = boto3.session.Session().client(
                "sqs",
                region_name=self.region,
                config=Config(
                    connect_timeout=3,
                    read_timeout=25,
                    retries={
                        "mode": "standard",
                        "total_max_attempts": 1,
                    },
                ),
            )
        return self._client

    def _receive(self) -> list[dict]:
        response = self._get_client().receive_message(
            QueueUrl=self.queue_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=20,
        )
        return response.get("Messages", [])

    def _delete(self, receipt_handle: str) -> None:
        self._get_client().delete_message(
            QueueUrl=self.queue_url,
            ReceiptHandle=receipt_handle,
        )

    async def poll_once(self) -> bool:
        messages = await asyncio.to_thread(self._receive)

        if not messages:
            return False

        return await self._process(messages[0])

    async def _process(self, message: dict) -> bool:
        try:
            event = WelcomeEmailEvent.model_validate_json(message["Body"])
            receipt_handle = message["ReceiptHandle"]
        except (ValidationError, KeyError, TypeError):
            logger.warning(
                "Invalid SQS message: message_id=%s",
                message.get("MessageId"),
            )
            return False

        try:
            result = await self.sender.send(
                welcome_email(
                    to=event.email,
                    username=event.username,
                    full_name=event.full_name,
                )
            )

            if not result.ok:
                logger.warning("Email failed: event_id=%s", event.event_id)
                return False

        except Exception as exc:
            logger.error(
                "Email processing failed: event_id=%s error=%s",
                event.event_id,
                type(exc).__name__,
            )
            return False

        try:
            await asyncio.to_thread(self._delete, receipt_handle)
        except (BotoCoreError, ClientError) as exc:
            logger.error(
                "SQS acknowledgement failed: event_id=%s error=%s",
                event.event_id,
                type(exc).__name__,
            )
            return False

        logger.info("SQS message acknowledged: event_id=%s", event.event_id)
        return True

    async def run(self, stop: asyncio.Event) -> None:
        try:
            while not stop.is_set():
                try:
                    await self.poll_once()
                except (BotoCoreError, ClientError) as exc:
                    logger.error("SQS polling failed: %s", type(exc).__name__)

                    try:
                        await asyncio.wait_for(stop.wait(), timeout=2)
                    except asyncio.TimeoutError:
                        pass
        finally:
            if self._owns_client and self._client is not None:
                await asyncio.to_thread(self._client.close)
                self._client = None