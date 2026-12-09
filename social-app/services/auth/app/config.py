"""Runtime configuration, loaded from environment variables / .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- service ---
    service_name: str = "auth-service"
    environment: str = "local"
    debug: bool = True

    # --- database ---
    # Async driver. Postgres in every real environment; SQLite is used by tests.
    database_url: str = "postgresql+asyncpg://social:social@localhost:5432/social_auth"
    db_echo: bool = False

    # --- security ---
    jwt_secret: str = "dev-only-change-me"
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


@lru_cache
def get_settings() -> Settings:
    """Cached so the whole process shares one Settings instance."""
    return Settings()
