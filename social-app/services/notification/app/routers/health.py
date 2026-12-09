"""Liveness probe."""

from fastapi import APIRouter

from app.config import get_settings
from app.schemas import HealthResponse
from app.senders.factory import get_sender

router = APIRouter(tags=["health"])
settings = get_settings()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=settings.service_name,
        environment=settings.environment,
        provider=get_sender().name,
    )


@router.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {"service": settings.service_name, "docs": "/docs"}
