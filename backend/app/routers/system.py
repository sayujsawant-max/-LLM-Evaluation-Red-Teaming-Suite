"""System diagnostics (Phase 12).

`GET /system/status` reports app/build + dependency health; `/system/demo-readiness`
returns a checklist used by the demo/interview flow. Neither exposes secrets.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import get_default_org
from app.models import (
    Dataset,
    EvalRun,
    EvalSuite,
    Organization,
    ProviderConfig,
    RedteamRun,
    ReportArtifact,
)
from app.services import cost_calculator

router = APIRouter(prefix="/system", tags=["system"])

# All shipped modules (Phases 1–11) are enabled in this build.
ENABLED_MODULES = {
    "providers": True,
    "datasets": True,
    "eval_engine": True,
    "judge_metrics": True,
    "rag_metrics": True,
    "redteam": True,
    "analytics": True,
    "ci_gates": True,
    "synthetic": True,
    "reports": True,
}


def _reportlab_available() -> bool:
    try:
        import reportlab  # noqa: F401

        return True
    except ImportError:
        return False


async def _db_status(db: AsyncSession) -> str:
    try:
        await db.execute(text("SELECT 1"))
        return "ok"
    except Exception:  # noqa: BLE001 - diagnostics never raise
        return "error"


def _redis_status() -> str:
    """Best-effort Redis check; never blocks and never requires Redis."""
    if not settings.REDIS_URL:
        return "not_configured"
    try:
        import redis  # type: ignore

        client = redis.Redis.from_url(
            settings.REDIS_URL, socket_connect_timeout=0.25, socket_timeout=0.25
        )
        client.ping()
        return "ok"
    except Exception:  # noqa: BLE001
        return "unavailable"


def _storage_status() -> str:
    from pathlib import Path

    try:
        root = Path(settings.STORAGE_DIR)
        root.mkdir(parents=True, exist_ok=True)
        return "ok" if root.is_dir() else "error"
    except Exception:  # noqa: BLE001
        return "error"


@router.get("/status", summary="System status + dependency health")
async def system_status(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return {
        "service": settings.SERVICE_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "auth_mode": settings.AUTH_MODE,
        "require_auth": settings.REQUIRE_AUTH,
        "database": await _db_status(db),
        "redis": _redis_status(),
        "storage": _storage_status(),
        "reportlab_available": _reportlab_available(),
        "celery_configured": bool(settings.REDIS_URL),
        "rate_limit_enabled": settings.RATE_LIMIT_ENABLED,
        "rate_limit_backend": settings.RATE_LIMIT_BACKEND,
        "pricing_as_of": cost_calculator.PRICING_AS_OF,
        "modules": ENABLED_MODULES,
    }


@router.get("/demo-readiness", summary="Demo/interview readiness checklist")
async def demo_readiness(
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> dict[str, Any]:
    async def _count(model, completed: bool = False) -> int:
        q = select(func.count()).select_from(model).where(model.org_id == org.id)
        if completed and hasattr(model, "status"):
            q = q.where(model.status == "completed")
        return int((await db.scalar(q)) or 0)

    providers = await _count(ProviderConfig)
    datasets = await _count(Dataset)
    suites = await _count(EvalSuite)
    eval_runs = await _count(EvalRun, completed=True)
    redteam_runs = await _count(RedteamRun, completed=True)
    reports = await _count(ReportArtifact)
    frontend_configured = bool(settings.FRONTEND_URL or settings.BACKEND_CORS_ORIGINS)

    checks = {
        "has_provider": providers > 0,
        "has_dataset": datasets > 0,
        "has_eval_suite": suites > 0,
        "has_completed_eval_run": eval_runs > 0,
        "has_completed_redteam_run": redteam_runs > 0,
        "has_report": reports > 0,
        "frontend_url_configured": frontend_configured,
    }

    warnings: list[str] = []
    if not checks["has_provider"]:
        warnings.append("No provider configured — add one or run the demo seed.")
    if not checks["has_completed_eval_run"]:
        warnings.append("No completed eval run — run the demo seed for demo data.")
    if not checks["has_completed_redteam_run"]:
        warnings.append("No completed red-team run — run the demo seed.")
    if not checks["has_report"]:
        warnings.append("No reports yet — generate one from a run or the leaderboard.")

    return {
        "ready": all(checks.values()),
        "checks": checks,
        "counts": {
            "providers": providers,
            "datasets": datasets,
            "eval_suites": suites,
            "completed_eval_runs": eval_runs,
            "completed_redteam_runs": redteam_runs,
            "reports": reports,
        },
        "warnings": warnings,
    }
