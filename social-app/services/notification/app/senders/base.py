"""The one interface every email backend implements."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    html: str
    text: str


@dataclass(frozen=True)
class SendResult:
    ok: bool
    provider: str
    message_id: str | None = None
    error: str | None = None


class EmailSendError(RuntimeError):
    """Raised when a provider definitively refuses to send."""


class EmailSender(ABC):
    """Swap implementations without touching a single route handler."""

    name: str = "base"

    @abstractmethod
    async def send(self, message: EmailMessage) -> SendResult: ...
