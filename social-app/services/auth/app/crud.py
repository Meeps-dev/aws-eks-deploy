"""Database access for users. Thin on purpose — no business rules live here."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.schemas import SignupRequest
from app.security import hash_password


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(func.lower(User.email) == email.lower()))


async def get_by_username(db: AsyncSession, username: str) -> User | None:
    return await db.scalar(select(User).where(func.lower(User.username) == username.lower()))


async def get_by_identifier(db: AsyncSession, identifier: str) -> User | None:
    """Look a user up by email *or* username — whichever they typed."""
    if "@" in identifier:
        return await get_by_email(db, identifier)
    return await get_by_username(db, identifier)


async def create_user(db: AsyncSession, payload: SignupRequest) -> User:
    user = User(
        email=payload.email.lower(),
        username=payload.username.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user
