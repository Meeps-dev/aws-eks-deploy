"""Login endpoint behaviour."""

from httpx import AsyncClient

LOGIN = "/api/v1/auth/login"


async def test_login_with_email(
    client: AsyncClient, registered_user: dict, signup_payload: dict
) -> None:
    response = await client.post(
        LOGIN,
        json={"identifier": signup_payload["email"], "password": signup_payload["password"]},
    )

    assert response.status_code == 200
    assert response.json()["user"]["id"] == registered_user["user"]["id"]
    assert response.json()["token"]["access_token"]


async def test_login_with_username(
    client: AsyncClient, registered_user: dict, signup_payload: dict
) -> None:
    response = await client.post(
        LOGIN, json={"identifier": "meeps", "password": signup_payload["password"]}
    )

    assert response.status_code == 200


async def test_login_with_wrong_password_is_rejected(
    client: AsyncClient, registered_user: dict, signup_payload: dict
) -> None:
    response = await client.post(
        LOGIN, json={"identifier": signup_payload["email"], "password": "WrongPassword1"}
    )

    assert response.status_code == 401


async def test_login_with_unknown_user_is_rejected(client: AsyncClient) -> None:
    response = await client.post(
        LOGIN, json={"identifier": "ghost@meepschat.live", "password": "SuperSecret123"}
    )

    assert response.status_code == 401


async def test_login_errors_do_not_leak_whether_the_account_exists(
    client: AsyncClient, registered_user: dict, signup_payload: dict
) -> None:
    """Wrong password and unknown user must be indistinguishable."""
    wrong_password = await client.post(
        LOGIN, json={"identifier": signup_payload["email"], "password": "WrongPassword1"}
    )
    unknown_user = await client.post(
        LOGIN, json={"identifier": "ghost@meepschat.live", "password": "WrongPassword1"}
    )

    assert wrong_password.status_code == unknown_user.status_code
    assert wrong_password.json()["detail"] == unknown_user.json()["detail"]


async def test_login_does_not_send_a_welcome_email(
    client: AsyncClient, registered_user: dict, signup_payload: dict, notifications
) -> None:
    notifications.calls.clear()

    await client.post(
        LOGIN,
        json={"identifier": signup_payload["email"], "password": signup_payload["password"]},
    )

    assert notifications.calls == []
