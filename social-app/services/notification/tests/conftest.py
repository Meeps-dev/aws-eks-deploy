"""Test fixtures for the notification service."""

import os
from collections.abc import AsyncGenerator

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("EMAIL_PROVIDER", "console")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.main import app  # noqa: E402
from app.senders.base import EmailMessage, EmailSender, SendResult  # noqa: E402
from app.senders.factory import get_sender  # noqa: E402


class FakeSender(EmailSender):
    """Captures messages instead of sending them."""

    name = "fake"

    def __init__(self, *, error: Exception | None = None) -> None:
        self.sent: list[EmailMessage] = []
        self.error = error

    async def send(self, message: EmailMessage) -> SendResult:
        self.sent.append(message)
        if self.error is not None:
            raise self.error
        return SendResult(ok=True, provider=self.name, message_id="fake-123")


@pytest.fixture
def sender() -> FakeSender:
    return FakeSender()


@pytest.fixture
async def client(sender: FakeSender) -> AsyncGenerator[AsyncClient, None]:
    app.dependency_overrides[get_sender] = lambda: sender

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def welcome_payload() -> dict:
    return {
        "email": "meeps@meepschat.live",
        "username": "meeps",
        "full_name": "Meeps Meeps",
    }
