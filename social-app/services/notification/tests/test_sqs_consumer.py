import json
import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from botocore.exceptions import ClientError

from app.consumers.sqs import SQSConsumer
from app.senders.base import EmailSendError, SendResult

QUEUE_URL = "https://sqs.eu-west-1.amazonaws.com/123456789012/welcome"

EVENT = {
    "event_type": "welcome_email.v1",
    "event_id": "550e8400-e29b-41d4-a716-446655440000",
    "occurred_at": "2026-12-23T11:00:00Z",
    "email": "user@example.com",
    "username": "meeps",
    "full_name": "Meeps User",
}


@pytest.fixture
def consumer():
    sqs = Mock()
    sender = Mock()
    sender.send = AsyncMock(
        return_value=SendResult(ok=True, provider="fake")
    )

    sqs.receive_message.return_value = {
        "Messages": [
            {
                "MessageId": "message-1",
                "ReceiptHandle": "receipt-1",
                "Body": json.dumps(EVENT),
            }
        ]
    }

    worker = SQSConsumer(
        QUEUE_URL, "eu-west-1", sender, client=sqs
    )

    return worker, sqs, sender


async def test_message_acknowledged_after_success(consumer):
    worker, sqs, sender = consumer

    async def send(message):
        assert message.to == EVENT["email"]
        sqs.delete_message.assert_not_called()
        return SendResult(ok=True, provider="fake")

    sender.send.side_effect = send

    assert await worker.poll_once() is True

    sqs.receive_message.assert_called_once_with(
        QueueUrl=QUEUE_URL,
        MaxNumberOfMessages=1,
        WaitTimeSeconds=20,
    )

    sqs.delete_message.assert_called_once_with(
        QueueUrl=QUEUE_URL,
        ReceiptHandle="receipt-1",
    )

async def test_shutdown_finishes_inflight_message(consumer):
    worker, sqs, sender = consumer

    stop = asyncio.Event()
    started = asyncio.Event()
    release = asyncio.Event()

    async def send(message):
        started.set()
        await release.wait()
        return SendResult(ok=True, provider="fake")

    sender.send.side_effect = send
    task = asyncio.create_task(worker.run(stop))

    try:
        await asyncio.wait_for(started.wait(), timeout=2)

        stop.set()
        sqs.delete_message.assert_not_called()
        assert not task.done()

    finally:
        stop.set()
        release.set()
        await asyncio.wait_for(task, timeout=2)

    sqs.delete_message.assert_called_once()
    sqs.receive_message.assert_called_once()


@pytest.mark.parametrize("body", ["invalid-json", "{}"])
async def test_invalid_message_is_not_acknowledged(consumer, body):
    worker, sqs, sender = consumer

    sqs.receive_message.return_value["Messages"][0]["Body"] = body

    assert await worker.poll_once() is False

    sender.send.assert_not_awaited()
    sqs.delete_message.assert_not_called()


async def test_email_exception_prevents_acknowledgement(consumer):
    worker, sqs, sender = consumer

    sender.send.side_effect = EmailSendError("Provider rejected email")

    assert await worker.poll_once() is False

    sqs.delete_message.assert_not_called()


async def test_unsuccessful_result_prevents_acknowledgement(consumer):
    worker, sqs, sender = consumer

    sender.send.return_value = SendResult(ok=False, provider="fake")

    assert await worker.poll_once() is False

    sqs.delete_message.assert_not_called()


async def test_acknowledgement_failure(consumer):
    worker, sqs, sender = consumer

    sqs.delete_message.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "Denied"}},
        "DeleteMessage",
    )

    assert await worker.poll_once() is False

    sender.send.assert_awaited_once()


async def test_empty_queue(consumer):
    worker, sqs, sender = consumer

    sqs.receive_message.return_value = {}

    assert await worker.poll_once() is False

    sender.send.assert_not_awaited()
    sqs.delete_message.assert_not_called()