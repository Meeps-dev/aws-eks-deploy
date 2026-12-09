"""Signup endpoint behaviour."""

import pytest
from httpx import AsyncClient

from tests.conftest import FakeNotificationClient

SIGNUP = "/api/v1/auth/signup"


async def test_signup_creates_user_and_returns_token(
    client: AsyncClient, signup_payload: dict
) -> None:
    response = await client.post(SIGNUP, json=signup_payload)

    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == signup_payload["email"]
    assert body["user"]["username"] == "meeps"
    assert body["user"]["full_name"] == "Meeps Meeps"
    assert body["user"]["is_active"] is True
    assert body["user"]["id"]
    assert body["token"]["access_token"]
    assert body["token"]["token_type"] == "bearer"
    assert body["token"]["expires_in"] > 0


async def test_signup_never_returns_the_password(
    client: AsyncClient, signup_payload: dict
) -> None:
    response = await client.post(SIGNUP, json=signup_payload)

    raw = response.text
    assert signup_payload["password"] not in raw
    assert "hashed_password" not in raw
    assert "password" not in response.json()["user"]


async def test_signup_triggers_welcome_email(
    client: AsyncClient, signup_payload: dict, notifications: FakeNotificationClient
) -> None:
    await client.post(SIGNUP, json=signup_payload)

    assert len(notifications.calls) == 1
    assert notifications.calls[0] == {
        "email": "meeps@meepschat.live",
        "username": "meeps",
        "full_name": "Meeps Meeps",
    }


async def test_signup_succeeds_even_if_notification_service_is_down(
    client: AsyncClient, signup_payload: dict, notifications: FakeNotificationClient
) -> None:
    """A dead notification service must never cost us a user."""
    notifications.raises = RuntimeError("notification-service is unreachable")

    response = await client.post(SIGNUP, json=signup_payload)

    assert response.status_code == 201
    assert notifications.calls  # it was attempted


async def test_signup_rejects_duplicate_email(
    client: AsyncClient, signup_payload: dict
) -> None:
    await client.post(SIGNUP, json=signup_payload)

    response = await client.post(
        SIGNUP, json={**signup_payload, "username": "someoneelse"}
    )

    assert response.status_code == 409
    assert "email" in response.json()["detail"].lower()


async def test_signup_rejects_duplicate_username_case_insensitively(
    client: AsyncClient, signup_payload: dict
) -> None:
    await client.post(SIGNUP, json=signup_payload)

    response = await client.post(
        SIGNUP,
        json={**signup_payload, "email": "other@meepschat.live", "username": "MEEPS"},
    )

    assert response.status_code == 409
    assert "username" in response.json()["detail"].lower()


async def test_signup_normalises_email_and_username_to_lowercase(
    client: AsyncClient, signup_payload: dict
) -> None:
    response = await client.post(
        SIGNUP,
        json={**signup_payload, "email": "MiXeD@Meepschat.Live", "username": "MiXeD"},
    )

    user = response.json()["user"]
    assert user["email"] == "mixed@meepschat.live"
    assert user["username"] == "mixed"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("email", "not-an-email"),
        ("email", ""),
        ("username", "ab"),  # too short
        ("username", "has spaces"),
        ("username", "has-dashes"),
        ("username", "a" * 31),  # too long
        ("password", "short"),  # under 8 chars
        ("password", "a" * 73),  # over bcrypt's 72-byte limit
        ("full_name", "   "),  # blank after strip
    ],
)
async def test_signup_validation_rejects_bad_input(
    client: AsyncClient, signup_payload: dict, field: str, value: str
) -> None:
    response = await client.post(SIGNUP, json={**signup_payload, field: value})

    assert response.status_code == 422


async def test_signup_requires_all_fields(client: AsyncClient) -> None:
    response = await client.post(SIGNUP, json={"email": "a@b.com"})

    assert response.status_code == 422
