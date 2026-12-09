"""Protected `/me` endpoint and health probes."""

from httpx import AsyncClient

from app.security import create_access_token

ME = "/api/v1/auth/me"


async def test_me_returns_the_current_user(
    client: AsyncClient, registered_user: dict
) -> None:
    token = registered_user["token"]["access_token"]

    response = await client.get(ME, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json() == registered_user["user"]


async def test_me_without_a_token_is_rejected(client: AsyncClient) -> None:
    response = await client.get(ME)

    assert response.status_code == 401


async def test_me_with_a_garbage_token_is_rejected(client: AsyncClient) -> None:
    response = await client.get(ME, headers={"Authorization": "Bearer not.a.jwt"})

    assert response.status_code == 401


async def test_me_with_an_expired_token_is_rejected(
    client: AsyncClient, registered_user: dict
) -> None:
    token, _ = create_access_token(
        subject=registered_user["user"]["id"], expires_minutes=-1
    )

    response = await client.get(ME, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


async def test_me_with_a_valid_token_for_a_deleted_user_is_rejected(
    client: AsyncClient,
) -> None:
    token, _ = create_access_token(subject="00000000-0000-0000-0000-000000000000")

    response = await client.get(ME, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


async def test_health_is_ok(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "auth-service"


async def test_readiness_checks_the_database(client: AsyncClient) -> None:
    response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
