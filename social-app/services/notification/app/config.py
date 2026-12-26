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

    # --- messaging ---
    notification_mode: Literal["http", "sqs"] = "http"
    sqs_queue_url: str | None = None

    # --- email ---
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


    @model_validator(mode="after")
    def check_sqs_settings(self) -> "Settings":
     if self.notification_mode == "sqs":
        if not self.aws_region.strip():
            raise ValueError("AWS_REGION is required in SQS mode")

        if not self.sqs_queue_url or not self.sqs_queue_url.strip():
            raise ValueError("SQS_QUEUE_URL is required in SQS mode")

     return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
