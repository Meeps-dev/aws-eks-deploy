"""Liveness and readiness probes."""

from fastapi import APIRouter, status
from sqlalchemy import text

from app.config import get_settings
from app.deps import DbSession
from app.schemas import HealthResponse

router = APIRouter(tags=["health"])
settings = get_settings()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Liveness — the process is up. No dependencies touched."""
    return HealthResponse(
        status="ok", service=settings.service_name, environment=settings.environment
    )


@router.get("/health/ready", response_model=HealthResponse)
async def readiness(db: DbSession) -> HealthResponse:
    """Readiness — we can actually reach the database."""
    await db.execute(text("SELECT 1"))
    return HealthResponse(
        status="ready", service=settings.service_name, environment=settings.environment
    )


@router.get("/", include_in_schema=False, status_code=status.HTTP_200_OK)
async def root() -> dict[str, str]:
    return {"service": settings.service_name, "docs": "/docs"}
