"""Signup, login and current-user endpoints."""

import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app import crud
from app.clients.notifications import NotificationTransport, get_notification_client
from app.deps import CurrentUser, DbSession
from app.schemas import AuthResponse, LoginRequest, SignupRequest, Token, UserRead
from app.security import create_access_token, verify_password

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

NotificationDep = Annotated[NotificationTransport, Depends(get_notification_client)]


async def _send_welcome_email(
    notifications: NotificationTransport, *, email: str, username: str, full_name: str
) -> None:
    """Background task wrapper.

    `NotificationClient` already swallows HTTP errors; this is the last line of
    defence so that *no* unexpected exception can escape a background task.
    """
    try:
        await notifications.send_welcome_email(
            email=email, username=username, full_name=full_name
        )
    except Exception:  # noqa: BLE001 - deliberately never propagate
        logger.exception("welcome email task failed for %s", email)


def _auth_response(user) -> AuthResponse:
    token, expires_in = create_access_token(subject=user.id)
    return AuthResponse(
        user=UserRead.model_validate(user),
        token=Token(access_token=token, expires_in=expires_in),
    )


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    payload: SignupRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    notifications: NotificationDep,
) -> AuthResponse:
    """Register a user, then fire off a welcome email in the background.

    The email is intentionally *not* awaited inline: a slow or dead
    notification service must not slow down or fail a signup.
    """
    if await crud.get_by_email(db, payload.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )
    if await crud.get_by_username(db, payload.username):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="This username is already taken"
        )

    user = await crud.create_user(db, payload)
    logger.info("user created: %s", user.username)

    background_tasks.add_task(
        _send_welcome_email,
        notifications,
        email=user.email,
        username=user.username,
        full_name=user.full_name,
    )

    return _auth_response(user)


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, db: DbSession) -> AuthResponse:
    user = await crud.get_by_identifier(db, payload.identifier)

    # Same error for "no such user" and "wrong password" — do not leak which
    # emails or usernames are registered.
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email/username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    return _auth_response(user)


@router.get("/me", response_model=UserRead)
async def me(current_user: CurrentUser) -> UserRead:
    return UserRead.model_validate(current_user)
