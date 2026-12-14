"""Unit tests for password hashing and JWT handling."""

import jwt
import pytest

from app.config import get_settings
from app.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

settings = get_settings()


def test_hash_is_not_the_plaintext() -> None:
    hashed = hash_password("SuperSecret123")

    assert hashed != "SuperSecret123"
    assert hashed.startswith("$2")


def test_hash_is_salted_so_the_same_password_hashes_differently() -> None:
    assert hash_password("SuperSecret123") != hash_password("SuperSecret123")


def test_verify_accepts_the_right_password() -> None:
    assert verify_password("SuperSecret123", hash_password("SuperSecret123"))


def test_verify_rejects_the_wrong_password() -> None:
    assert not verify_password("WrongPassword1", hash_password("SuperSecret123"))


def test_verify_returns_false_for_a_malformed_hash() -> None:
    assert not verify_password("SuperSecret123", "not-a-bcrypt-hash")


def test_verify_handles_unicode_passwords() -> None:
    password = "pässwörd–🎉123"

    assert verify_password(password, hash_password(password))


def test_access_token_round_trips() -> None:
    token, expires_in = create_access_token(subject="user-123")

    payload = decode_access_token(token)

    assert payload["sub"] == "user-123"
    assert payload["iss"] == settings.service_name
    assert expires_in == settings.access_token_expire_minutes * 60


def test_expired_token_is_rejected() -> None:
    token, _ = create_access_token(subject="user-123", expires_minutes=-1)

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_token_signed_with_another_secret_is_rejected() -> None:
    forged = jwt.encode(
        {"sub": "user-123", "iss": settings.service_name},
        "test-only-forged-jwt-signing-key-9876543210abcdef",
        algorithm="HS256",
    )

    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(forged)


def test_tampered_token_is_rejected() -> None:
    token, _ = create_access_token(subject="user-123")

    with pytest.raises(jwt.PyJWTError):
        decode_access_token(token[:-3] + "aaa")
