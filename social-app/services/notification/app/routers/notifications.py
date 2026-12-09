"""Notification endpoints. Today: one channel (email), one event (welcome)."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas import NotificationAccepted, WelcomeEmailRequest
from app.senders.base import EmailSender, EmailSendError
from app.senders.factory import get_sender
from app.templates import welcome_email

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])

SenderDep = Annotated[EmailSender, Depends(get_sender)]


@router.post(
    "/welcome",
    response_model=NotificationAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def send_welcome(payload: WelcomeEmailRequest, sender: SenderDep) -> NotificationAccepted:
    """Build and send the 'welcome on board' email."""
    message = welcome_email(
        to=payload.email, username=payload.username, full_name=payload.full_name
    )

    try:
        result = await sender.send(message)
    except EmailSendError as exc:
        # 502: we're fine, the upstream provider is not. Caller may retry.
        logger.error("welcome email failed for %s: %s", payload.email, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Email provider error: {exc}",
        ) from exc

    return NotificationAccepted(
        status="sent",
        channel="email",
        provider=result.provider,
        recipient=payload.email,
        provider_message_id=result.message_id,
    )
