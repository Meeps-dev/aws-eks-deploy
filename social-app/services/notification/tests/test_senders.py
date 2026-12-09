"""Email backends and sender selection."""

from email.header import Header
from unittest.mock import patch

import boto3
import pytest
from botocore.exceptions import EndpointConnectionError
from botocore.stub import Stubber
from pydantic import ValidationError

from app.config import Settings
from app.senders.base import EmailMessage, EmailSendError
from app.senders.console import ConsoleEmailSender
from app.senders.ses import SesEmailSender

MESSAGE = EmailMessage(
    to="meeps@meepschat.live",
    subject="Welcome on board, Meeps! 🎉",
    html="<p>hi</p>",
    text="hi",
)
SENDER = "Meeps <hello@meepschat.live>"
REGION = "us-east-1"


@pytest.fixture
def ses_stub(monkeypatch):
    session = boto3.session.Session(aws_access_key_id="test", aws_secret_access_key="test")
    client = session.client("sesv2", region_name=REGION)
    monkeypatch.setattr(boto3.session, "Session", lambda: session)
    monkeypatch.setattr(session, "client", lambda *args, **kwargs: client)
    with Stubber(client) as stub:
        yield stub
        stub.assert_no_pending_responses()


async def test_console_sender_always_succeeds() -> None:
    result = await ConsoleEmailSender().send(MESSAGE)

    assert result.ok is True
    assert result.provider == "console"
    assert result.message_id.startswith("console-")


async def test_console_sender_logs_the_email(caplog) -> None:
    with caplog.at_level("INFO"):
        await ConsoleEmailSender().send(MESSAGE)

    assert "meeps@meepschat.live" in caplog.text
    assert "Welcome on board" in caplog.text


@pytest.mark.parametrize("reply_to", ["", "support@meepschat.live"])
async def test_ses_sends_the_expected_request(ses_stub, reply_to) -> None:
    expected = {
        "FromEmailAddress": SENDER,
        "Destination": {"ToAddresses": [MESSAGE.to]},
        "Content": {
            "Simple": {
                "Subject": {"Data": Header(MESSAGE.subject, "utf-8").encode(), "Charset": "UTF-8"},
                "Body": {
                    "Html": {"Data": MESSAGE.html, "Charset": "UTF-8"},
                    "Text": {"Data": MESSAGE.text, "Charset": "UTF-8"},
                },
            },
        },
    }
    if reply_to:
        expected["ReplyToAddresses"] = [reply_to]
    ses_stub.add_response("send_email", {"MessageId": "ses-abc-123"}, expected)

    result = await SesEmailSender(region=REGION, sender=SENDER, reply_to=reply_to).send(MESSAGE)

    assert result.ok is True
    assert result.provider == "ses"
    assert result.message_id == "ses-abc-123"


async def test_ses_raises_on_a_rejected_email(ses_stub) -> None:
    ses_stub.add_client_error(
        "send_email", service_error_code="MessageRejected", http_status_code=400
    )

    with pytest.raises(EmailSendError, match="MessageRejected"):
        await SesEmailSender(region=REGION, sender=SENDER).send(MESSAGE)


async def test_ses_raises_when_unreachable() -> None:
    with patch("boto3.session.Session") as session:
        client = session.return_value.client.return_value
        client.send_email.side_effect = EndpointConnectionError(endpoint_url="https://example.com")

        with pytest.raises(EmailSendError, match="EndpointConnectionError"):
            await SesEmailSender(region=REGION, sender=SENDER).send(MESSAGE)

        session.return_value.client.assert_called_once()
        assert session.return_value.client.call_args.args == ("sesv2",)
        assert session.return_value.client.call_args.kwargs["region_name"] == REGION


def _sender_for(monkeypatch, **overrides):
    from app.senders import factory

    settings = Settings(**overrides)
    monkeypatch.setattr(factory, "get_settings", lambda: settings)
    factory.get_sender.cache_clear()
    try:
        return factory.get_sender()
    finally:
        factory.get_sender.cache_clear()


def test_factory_returns_console_by_default(monkeypatch) -> None:
    assert _sender_for(monkeypatch, email_provider="console").name == "console"


def test_factory_returns_ses_when_configured(monkeypatch) -> None:
    sender = _sender_for(monkeypatch, email_provider="ses", aws_region=REGION, email_from=SENDER)

    assert isinstance(sender, SesEmailSender)


@pytest.mark.parametrize(("region", "sender"), [("", SENDER), (REGION, ""), (" ", SENDER)])
def test_ses_requires_a_region_and_sender(region, sender) -> None:
    with pytest.raises(ValidationError, match="AWS_REGION and EMAIL_FROM"):
        Settings(email_provider="ses", aws_region=region, email_from=sender)
