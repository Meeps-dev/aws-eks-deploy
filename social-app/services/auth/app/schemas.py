"""Request/response contracts. These are the public API of the auth service."""

import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, field_validator

USERNAME_RE = re.compile(r"^[a-zA-Z0-9._]+$")


class SignupRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=30)
    full_name: str = Field(min_length=1, max_length=120)
    # bcrypt only reads the first 72 bytes, so we cap the input rather than
    # silently truncating it later.
    password: str = Field(min_length=8, max_length=72)

    @field_validator("username")
    @classmethod
    def username_charset(cls, v: str) -> str:
        if not USERNAME_RE.match(v):
            raise ValueError("username may only contain letters, numbers, dots and underscores")
        return v.lower()

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("full_name must not be blank")
        return stripped

class WelcomeEmailEvent(BaseModel):
    event_type: Literal["welcome_email.v1"]
    event_id: UUID
    occurred_at: AwareDatetime
    email: EmailStr
    username: str = Field(min_length=1, max_length=30)
    full_name: str = Field(min_length=1, max_length=120)


class LoginRequest(BaseModel):
    # Users can log in with either their email or their username.
    identifier: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=72)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    username: str
    full_name: str
    is_active: bool
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AuthResponse(BaseModel):
    """Returned by both signup and login so the frontend has one shape to handle."""

    user: UserRead
    token: Token


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
