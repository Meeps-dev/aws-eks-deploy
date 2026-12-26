"""Verify mounted credentials and RDS TLS for cloud Auth."""

import ssl
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import load_settings
from app.database import database_connect_args

CA_FILE = Path(__file__).resolve().parents[3] / "certificates" / "rds-eu-west-1-bundle.pem"
MOUNTED_DB_URL = "postgresql+asyncpg://auth_app:fixture-password@rds.example/social_auth"
MOUNTED_JWT_SECRET = "fixture-mounted-jwt-secret-0123456789"


@pytest.fixture
def cloud_secrets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("ENVIRONMENT", "dev")
    monkeypatch.setenv("DB_SSL_CA_FILE", str(CA_FILE))
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://env_app:env-password@db/social_auth")
    monkeypatch.setenv("JWT_SECRET", "fixture-environment-jwt-secret-0123456789")
    (tmp_path / "database_url").write_text(MOUNTED_DB_URL)
    (tmp_path / "jwt_secret").write_text(MOUNTED_JWT_SECRET)
    return tmp_path


def test_mounted_secrets_take_precedence_and_tls_verifies_rds(cloud_secrets: Path) -> None:
    settings = load_settings(cloud_secrets)

    assert settings.database_url == MOUNTED_DB_URL
    assert settings.jwt_secret == MOUNTED_JWT_SECRET
    assert MOUNTED_DB_URL not in repr(settings)
    assert MOUNTED_JWT_SECRET not in repr(settings)

    context = database_connect_args(settings)["ssl"]
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname
    assert context.get_ca_certs()


@pytest.mark.parametrize("filename", ["database_url", "jwt_secret"])
def test_cloud_requires_mounted_secret(cloud_secrets: Path, filename: str) -> None:
    (cloud_secrets / filename).unlink()

    with pytest.raises(RuntimeError, match=f"Required mounted secret missing: {filename}"):
        load_settings(cloud_secrets)


@pytest.mark.parametrize(
    "database_url",
    [
        MOUNTED_DB_URL.replace("auth_app", "social"),
        MOUNTED_DB_URL.replace("auth_app", "meeps_admin"),
        f"{MOUNTED_DB_URL}?user=meeps_admin",
    ],
)
def test_cloud_rejects_forbidden_database_user(cloud_secrets: Path, database_url: str) -> None:
    (cloud_secrets / "database_url").write_text(database_url)

    with pytest.raises(ValidationError, match="dedicated application database role"):
        load_settings(cloud_secrets)


def test_malformed_database_url_hides_credentials(cloud_secrets: Path) -> None:
    (cloud_secrets / "database_url").write_text(
        MOUNTED_DB_URL.replace("rds.example", "rds.example:invalid-port")
    )

    with pytest.raises(ValidationError, match="Invalid database URL") as exc_info:
        load_settings(cloud_secrets)

    assert "fixture-password" not in str(exc_info.value)


def test_cloud_rejects_short_jwt_secret(cloud_secrets: Path) -> None:
    (cloud_secrets / "jwt_secret").write_text("short")

    with pytest.raises(ValidationError, match="Cloud JWT secret must be at least 32 bytes"):
        load_settings(cloud_secrets)


def test_cloud_requires_rds_ca_bundle(cloud_secrets: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DB_SSL_CA_FILE", str(cloud_secrets / "missing.pem"))

    with pytest.raises(ValidationError, match="Cloud requires a valid RDS CA bundle"):
        load_settings(cloud_secrets)
