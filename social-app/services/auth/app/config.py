"""Runtime configuration from mounted secrets, environment variables, and .env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    # --- service ---
    service_name: str = "auth-service"
    environment: str = "local"
    debug: bool = True

    # --- messaging ---
    notification_mode: Literal["http", "sqs"] = "http"
    aws_region: str = "eu-west-1"
    sqs_queue_url: str | None = None

    # --- database ---
    # Async driver. Postgres in every real environment; SQLite is used by tests.
    database_url: str = Field(
        default="postgresql+asyncpg://social:social@localhost:5432/social_auth",
        repr=False,
    )
    db_echo: bool = False
    db_ssl_ca_file: Path | None = None

    # --- security ---
    jwt_secret: str = Field(default="dev-only-change-me", repr=False)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24  # 24h

    # --- downstream services ---
    notification_service_url: str = "http://localhost:8002"
    notification_timeout_seconds: float = 5.0

    # --- http ---
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "https://meepschat.live",
        "https://www.meepschat.live",
    ]

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return init_settings, file_secret_settings, env_settings, dotenv_settings

    @model_validator(mode="after")
    def validate_sqs_settings(self) -> "Settings":
        if self.notification_mode == "sqs":
            if not self.sqs_queue_url or not self.sqs_queue_url.strip():
                raise ValueError("SQS_QUEUE_URL is required in SQS mode")

            if not self.aws_region.strip():
                raise ValueError("AWS_REGION is required in SQS mode")

        return self

    @model_validator(mode="after")
    def validate_cloud_settings(self) -> "Settings":
        if self.environment in {"local", "test"}:
            return self

        try:
            url = make_url(self.database_url)
        except (ArgumentError, ValueError):
            raise ValueError("Invalid database URL") from None

        if (
            url.drivername != "postgresql+asyncpg"
            or not url.host
            or not url.username
            or not url.password
            or not url.database
        ):
            raise ValueError("Cloud requires PostgreSQL credentials")

        # SQLAlchemy applies the query's user value over the URL username.
        if url.username in {"social", "meeps_admin"} or "user" in url.query:
            raise ValueError("Cloud requires a dedicated application database role")

        if len(self.jwt_secret.encode()) < 32:
            raise ValueError("Cloud JWT secret must be at least 32 bytes")

        if self.db_ssl_ca_file is None or not self.db_ssl_ca_file.is_file():
            raise ValueError("Cloud requires a valid RDS CA bundle")

        return self


def load_settings(secrets_dir: Path) -> Settings:
    config = Settings(_secrets_dir=secrets_dir if secrets_dir.is_dir() else None)
    if config.environment not in {"local", "test"}:
        for filename in ("database_url", "jwt_secret"):
            if not (secrets_dir / filename).is_file():
                raise RuntimeError(f"Required mounted secret missing: {filename}")
    return config


@lru_cache
def get_settings() -> Settings:
    """Cached so the whole process shares one Settings instance."""
    return load_settings(Path("/mnt/secrets-store"))
