"""Password hashing and JWT issuing/decoding.

Kept dependency-light on purpose: `bcrypt` and `PyJWT` directly, no passlib.
"""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import get_settings

settings = get_settings()

BCRYPT_MAX_BYTES = 72


def hash_password(password: str) -> str:
    """Hash a plaintext password with a per-password bcrypt salt."""
    pw_bytes = password.encode("utf-8")[:BCRYPT_MAX_BYTES]
    return bcrypt.hashpw(pw_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Constant-time check of a plaintext password against a stored hash."""
    try:
        return bcrypt.checkpw(
            password.encode("utf-8")[:BCRYPT_MAX_BYTES], hashed.encode("utf-8")
        )
    except (ValueError, TypeError):
        # Malformed / non-bcrypt hash in the DB — never raise to the caller.
        return False


def create_access_token(subject: str, expires_minutes: int | None = None) -> tuple[str, int]:
    """Issue a signed JWT. Returns (token, lifetime_in_seconds)."""
    lifetime = expires_minutes or settings.access_token_expire_minutes
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=lifetime)
    payload = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "iss": settings.service_name,
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, lifetime * 60


def decode_access_token(token: str) -> dict:
    """Decode and verify a JWT. Raises `jwt.PyJWTError` on any problem."""
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        issuer=settings.service_name,
    )
