"""Runtime configuration for the notification service."""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- service ---
    service_name: str = "notification-service"
    environment: str = "local"
    debug: bool = True

    email_provider: Literal["ses", "console"] = "console"
    aws_region: str = ""
    email_from: str = ""
    email_reply_to: str = ""

    app_url: str = "https://meepschat.live"

    cors_origins: list[str] = ["http://localhost:8001"]

    @model_validator(mode="after")
    def check_ses_settings(self) -> "Settings":
        if self.email_provider == "ses" and not (
            self.aws_region.strip() and self.email_from.strip()
        ):
            raise ValueError("SES delivery requires AWS_REGION and EMAIL_FROM")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
