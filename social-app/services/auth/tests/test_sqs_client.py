from unittest.mock import Mock

from botocore.exceptions import ClientError

from app.clients.sqs import SQSNotificationClient
from app.schemas import WelcomeEmailEvent

QUEUE_URL = "https://sqs.eu-west-1.amazonaws.com/123456789012/welcome"

USER = {
    "email": "user@example.com",
    "username": "meeps",
    "full_name": "Meeps User",
}


async def test_welcome_event_is_published():
    sqs = Mock()
    sqs.send_message.return_value = {"MessageId": "message-1"}

    producer = SQSNotificationClient(
        QUEUE_URL, "eu-west-1", client=sqs
    )

    assert await producer.send_welcome_email(**USER) is True

    sqs.send_message.assert_called_once()
    arguments = sqs.send_message.call_args.kwargs

    assert arguments["QueueUrl"] == QUEUE_URL

    event = WelcomeEmailEvent.model_validate_json(
        arguments["MessageBody"]
    )

    assert event.event_type == "welcome_email.v1"
    assert event.event_id
    assert event.occurred_at.tzinfo is not None
    assert event.email == USER["email"]
    assert event.username == USER["username"]
    assert event.full_name == USER["full_name"]


async def test_enqueue_failure_returns_false():
    sqs = Mock()
    sqs.send_message.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "Denied"}},
        "SendMessage",
    )

    producer = SQSNotificationClient(
        QUEUE_URL, "eu-west-1", client=sqs
    )

    assert await producer.send_welcome_email(**USER) is False