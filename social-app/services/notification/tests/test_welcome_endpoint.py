"""The /welcome endpoint."""

import pytest
from httpx import AsyncClient

from app.senders.base import EmailSendError
from tests.conftest import FakeSender

WELCOME = "/api/v1/notifications/welcome"


async def test_welcome_returns_202_and_sends_one_email(
    client: AsyncClient, welcome_payload: dict, sender: FakeSender
) -> None:
    response = await client.post(WELCOME, json=welcome_payload)

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "sent"
    assert body["channel"] == "email"
    assert body["recipient"] == "meeps@meepschat.live"
    assert body["provider_message_id"] == "fake-123"
    assert len(sender.sent) == 1


async def test_welcome_email_is_addressed_and_personalised(
    client: AsyncClient, welcome_payload: dict, sender: FakeSender
) -> None:
    await client.post(WELCOME, json=welcome_payload)

    message = sender.sent[0]
    assert message.to == "meeps@meepschat.live"
    assert "Welcome on board" in message.subject
    assert "Meeps" in message.subject
    assert "@meeps" in message.html
    assert message.text and message.html


async def test_welcome_works_without_a_full_name(
    client: AsyncClient, sender: FakeSender
) -> None:
    response = await client.post(
        WELCOME, json={"email": "meeps@meepschat.live", "username": "meeps"}
    )

    assert response.status_code == 202
    assert "meeps!" in sender.sent[0].subject


async def test_provider_failure_surfaces_as_502(
    client: AsyncClient, welcome_payload: dict, sender: FakeSender
) -> None:
    sender.error = EmailSendError("Amazon SES rejected the email (MessageRejected)")

    response = await client.post(WELCOME, json=welcome_payload)

    assert response.status_code == 502
    assert "MessageRejected" in response.json()["detail"]


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "username": "meeps"},
        {"email": "meeps@meepschat.live"},  # missing username
        {"username": "meeps"},  # missing email
        {"email": "meeps@meepschat.live", "username": ""},
        {"email": "meeps@meepschat.live", "username": "a" * 31},
    ],
)
async def test_invalid_payloads_are_rejected(client: AsyncClient, payload: dict) -> None:
    response = await client.post(WELCOME, json=payload)

    assert response.status_code == 422


async def test_health_reports_the_service(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "notification-service"
