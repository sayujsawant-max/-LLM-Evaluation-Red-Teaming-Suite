"""Health, readiness, and version endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.database import ping_db
from app.schemas.common import HealthResponse, ReadyResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
async def health() -> HealthResponse:
    """Liveness probe — returns 200 as long as the process is up."""
    return HealthResponse(
        status="ok",
        service=settings.SERVICE_NAME,
        version=settings.VERSION,
    )


@router.get(
    "/health/ready",
    response_model=ReadyResponse,
    summary="Readiness check (dependencies)",
)
async def ready() -> ReadyResponse:
    """Readiness probe — verifies downstream dependencies are reachable.

    Redis is reported as ``True`` for now (Celery wiring lands in a later
    phase); the database is checked live.
    """
    db_ok = await ping_db()
    return ReadyResponse(
        status="ok" if db_ok else "degraded",
        service=settings.SERVICE_NAME,
        version=settings.VERSION,
        checks={"database": db_ok, "redis": True},
    )


@router.get("/version", response_model=HealthResponse, summary="Service version")
async def version() -> HealthResponse:
    """Return the running service version."""
    return HealthResponse(
        status="ok",
        service=settings.SERVICE_NAME,
        version=settings.VERSION,
    )
