"""Request/response contracts for the notification service."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field , AwareDatetime


class WelcomeEmailRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=1, max_length=30)
    full_name: str = Field(default="", max_length=120)


class WelcomeEmailEvent(WelcomeEmailRequest):
    event_type: Literal["welcome_email.v1"]
    event_id: UUID
    occurred_at: AwareDatetime
    full_name: str = Field(min_length=1, max_length=120)


class NotificationAccepted(BaseModel):
    status: str
    channel: str
    provider: str
    recipient: EmailStr
    provider_message_id: str | None = None


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    provider: str
