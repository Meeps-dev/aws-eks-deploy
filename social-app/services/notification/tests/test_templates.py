"""The welcome email template."""

from app.templates import welcome_email


def test_uses_the_first_name_when_a_full_name_is_given() -> None:
    message = welcome_email(to="meeps@x.com", username="meeps", full_name="Meeps User")

    assert "Meeps!" in message.subject
    assert "User" not in message.subject


def test_falls_back_to_the_username_when_no_full_name() -> None:
    message = welcome_email(to="meeps@x.com", username="meeps", full_name="")

    assert "meeps" in message.subject


def test_contains_both_a_text_and_an_html_part() -> None:
    message = welcome_email(to="meeps@x.com", username="meeps", full_name="Meeps Meeps")

    assert message.text.strip()
    assert message.html.strip().startswith("<!DOCTYPE html>")


def test_includes_the_app_url_and_handle() -> None:
    message = welcome_email(to="meeps@x.com", username="meeps", full_name="Meeps Meeps")

    assert "meepschat.live" in message.html
    assert "meepschat.live" in message.text
    assert "@meeps" in message.html


def test_escapes_html_in_user_supplied_names() -> None:
    """A username must never be able to inject markup into the email body."""
    message = welcome_email(
        to="meeps@x.com", username="<script>alert(1)</script>", full_name="<b>Bad</b>"
    )

    assert "<script>" not in message.html
    assert "&lt;script&gt;" in message.html
    assert "<b>Bad</b>" not in message.html


def test_recipient_is_carried_through() -> None:
    assert welcome_email(to="meeps@x.com", username="meeps").to == "meeps@x.com"
