"""Email content. Plain functions in, `EmailMessage` out — trivially testable."""

import html as html_lib

from app.config import get_settings
from app.senders.base import EmailMessage

settings = get_settings()


def _display_name(username: str, full_name: str) -> str:
    name = (full_name or "").strip() or username
    # Emails are HTML — never interpolate user input without escaping it.
    return html_lib.escape(name.split(" ")[0])


def welcome_email(*, to: str, username: str, full_name: str = "") -> EmailMessage:
    url = settings.app_url
    first_name = _display_name(username, full_name)
    safe_username = html_lib.escape(username)

    subject = f"Welcome on board, {first_name}! 🎉"

    text = (
        f"Welcome on board, {first_name}!\n\n"
        f"Your socialapp account @{username} is ready.\n\n"
        f"You're all set — hop in and start sharing: {url}\n\n"
        "— The socialapp team\n"
        f"You received this email because you signed up at {url}."
    )

    html = f"""\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="margin:0;padding:0;background:#fafafa;
             font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',
             Roboto,Helvetica,Arial,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
         style="background:#fafafa;padding:32px 16px;">
    <tr><td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
             style="max-width:520px;background:#ffffff;border:1px solid #dbdbdb;
                    border-radius:16px;overflow:hidden;">
        <tr>
          <td style="background:linear-gradient(90deg,#833ab4 0%,#fd1d1d 55%,#fcb045 100%);
                     padding:36px 32px;text-align:center;">
            <div style="font-size:30px;font-weight:700;color:#ffffff;
                        letter-spacing:-0.5px;">socialapp</div>
          </td>
        </tr>
        <tr>
          <td style="padding:36px 32px 8px;">
            <h1 style="margin:0 0 12px;font-size:24px;line-height:1.3;color:#111;">
              Welcome on board, {first_name}! 🎉
            </h1>
            <p style="margin:0 0 16px;font-size:16px;line-height:1.6;color:#3c3c3c;">
              Your account <strong>@{safe_username}</strong> is live.
              You're officially part of socialapp.
            </p>
            <p style="margin:0 0 28px;font-size:16px;line-height:1.6;color:#3c3c3c;">
              Add a photo, find a few people you know, and post something worth scrolling for.
            </p>
            <div style="text-align:center;padding-bottom:8px;">
              <a href="{url}"
                 style="display:inline-block;background:#0095f6;color:#ffffff;text-decoration:none;
                        font-size:15px;font-weight:600;padding:13px 30px;border-radius:10px;">
                Open socialapp
              </a>
            </div>
          </td>
        </tr>
        <tr>
          <td style="padding:24px 32px 32px;">
            <hr style="border:none;border-top:1px solid #efefef;margin:0 0 16px;">
            <p style="margin:0;font-size:12px;line-height:1.6;color:#8e8e8e;text-align:center;">
              You received this email because you signed up at
              <a href="{url}" style="color:#8e8e8e;">{url}</a>.<br>
              © socialapp
            </p>
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""

    return EmailMessage(to=to, subject=subject, html=html, text=text)
