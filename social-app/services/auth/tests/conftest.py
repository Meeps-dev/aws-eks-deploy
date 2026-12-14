"""Test fixtures.

Every test runs against a throwaway in-memory SQLite database and a fake
notification client, so the suite needs neither Postgres nor a network.
"""

import os
from collections.abc import AsyncGenerator

os.environ.setdefault("JWT_SECRET", "test-only-auth-jwt-signing-key-0123456789abcdef")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("DEBUG", "false")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.clients.notifications import get_notification_client  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


class FakeNotificationClient:
    """Records calls instead of making HTTP requests."""

    def __init__(self, *, should_fail: bool = False, raises: Exception | None = None) -> None:
        self.calls: list[dict] = []
        self.should_fail = should_fail
        self.raises = raises

    async def send_welcome_email(self, *, email: str, username: str, full_name: str) -> bool:
        self.calls.append({"email": email, "username": username, "full_name": full_name})
        if self.raises is not None:
            raise self.raises
        return not self.should_fail


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
def notifications() -> FakeNotificationClient:
    return FakeNotificationClient()


@pytest.fixture
async def client(
    db_session: AsyncSession, notifications: FakeNotificationClient
) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_notification_client] = lambda: notifications

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def signup_payload() -> dict:
    return {
        "email": "meeps@meepschat.live",
        "username": "meeps",
        "full_name": "Meeps Meeps",
        "password": "SuperSecret123",
        "jwt_secret_key": "test-only-auth-jwt-signing-key-0123456789abcdef"
    }


@pytest.fixture
async def registered_user(client: AsyncClient, signup_payload: dict) -> dict:
    response = await client.post("/api/v1/auth/signup", json=signup_payload)
    assert response.status_code == 201
    return response.json()
