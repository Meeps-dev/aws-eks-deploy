"""The real NotificationClient, with the HTTP layer mocked."""

import json

import httpx
import pytest

from app.clients.notifications import NotificationClient

USER = {"email": "meeps@meepschat.live", "username": "meeps", "full_name": "Meeps Meeps"}


def _client_with_handler(handler) -> NotificationClient:
    """Patch httpx.AsyncClient so no real socket is ever opened."""
    transport = httpx.MockTransport(handler)

    class _PatchedAsyncClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    return _PatchedAsyncClient


@pytest.fixture
def patch_httpx(monkeypatch):
    def _patch(handler):
        monkeypatch.setattr(httpx, "AsyncClient", _client_with_handler(handler))

    return _patch


async def test_posts_the_expected_payload(patch_httpx) -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["json"] = json.loads(request.read())
        return httpx.Response(202, json={"status": "sent"})

    patch_httpx(handler)

    ok = await NotificationClient(base_url="http://notify:8002").send_welcome_email(**USER)

    assert ok is True
    assert seen["url"] == "http://notify:8002/api/v1/notifications/welcome"
    assert seen["json"] == USER


async def test_returns_false_when_the_service_returns_an_error(patch_httpx) -> None:
    patch_httpx(lambda request: httpx.Response(500, json={"detail": "boom"}))

    assert await NotificationClient().send_welcome_email(**USER) is False


async def test_returns_false_when_the_service_is_unreachable(patch_httpx) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    patch_httpx(handler)

    assert await NotificationClient().send_welcome_email(**USER) is False


async def test_returns_false_on_timeout(patch_httpx) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    patch_httpx(handler)

    assert await NotificationClient().send_welcome_email(**USER) is False


def test_trailing_slash_in_base_url_does_not_double_up() -> None:
    assert NotificationClient(base_url="http://notify:8002/").base_url == "http://notify:8002"
