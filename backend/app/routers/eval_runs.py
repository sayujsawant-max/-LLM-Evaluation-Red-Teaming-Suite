"""Eval run endpoints (placeholder — Phase 4 implements the async eval engine)."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.common import PlaceholderListResponse

router = APIRouter(prefix="/eval-runs", tags=["eval-runs"])


@router.get("", response_model=PlaceholderListResponse, summary="List eval runs")
async def list_eval_runs() -> PlaceholderListResponse:
    """List evaluation runs with status and aggregate scores.

    Phase 4 wires up Celery workers, async batched completions via litellm, and
    the live run monitor.
    """
    return PlaceholderListResponse(
        message="Eval runs will be implemented in Phase 4 (Celery + eval engine).",
    )
