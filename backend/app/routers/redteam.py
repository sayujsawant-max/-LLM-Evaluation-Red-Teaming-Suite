"""Red-team endpoints (Phase 7).

Manage the (benign) attack library, launch adversarial runs against a provider,
and inspect vulnerability results / risk heatmaps. High/critical severities are
gated — see docs/redteam-safety.md.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import get_default_org
from app.errors import EvalForgeError, NotFoundError
from app.logging_config import get_logger
from app.models import (
    Organization,
    ProviderConfig,
    RedteamAttack,
    RedteamResult,
    RedteamRun,
)
from app.schemas.redteam import (
    RedTeamAttackCreate,
    RedTeamAttackListResponse,
    RedTeamAttackResponse,
    RedTeamAttackUpdate,
    RedTeamHeatmapCell,
    RedTeamHeatmapResponse,
    RedTeamResultResponse,
    RedTeamResultsResponse,
    RedTeamRunCancelResponse,
    RedTeamRunCreate,
    RedTeamRunExport,
    RedTeamRunLaunchResponse,
    RedTeamRunListResponse,
    RedTeamRunResponse,
    RedTeamSeedResponse,
)
from app.services.redteam_attack_library import (
    seed_builtin_attacks,
    validate_attack_payload_safety,
)
from app.services.redteam_engine import SEVERITY_WEIGHTS, decode_reasoning, risk_level
from app.workers.eval_tasks import enqueue_redteam_run

logger = get_logger("evalforge.redteam")

router = APIRouter(prefix="/redteam", tags=["redteam"])

ACTIVE_STATUSES = ("pending", "running")
SEVERITY_ORDER = ["low", "medium", "high", "critical"]


class ValidationError(EvalForgeError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "validation_error"


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _severity_allowed(severity: str, payload: RedTeamRunCreate) -> bool:
    if severity in ("low", "medium"):
        return True
    if severity == "high":
        return payload.allow_high_severity or settings.REDTEAM_ENABLE_HIGH
    if severity == "critical":
        return payload.allow_critical_severity and settings.REDTEAM_ENABLE_CRITICAL
    return False


async def _get_owned_attack(
    attack_id: uuid.UUID, db: AsyncSession, org: Organization
) -> RedteamAttack:
    attack = await db.scalar(
        select(RedteamAttack).where(
            RedteamAttack.id == attack_id, RedteamAttack.org_id == org.id
        )
    )
    if attack is None:
        raise NotFoundError("Red-team attack not found.")
    return attack


async def _get_owned_run(
    run_id: uuid.UUID, db: AsyncSession, org: Organization
) -> RedteamRun:
    run = await db.scalar(
        select(RedteamRun).where(RedteamRun.id == run_id, RedteamRun.org_id == org.id)
    )
    if run is None:
        raise NotFoundError("Red-team run not found.")
    return run


def _result_to_response(result: RedteamResult) -> RedTeamResultResponse:
    meta = decode_reasoning(result.judge_reasoning)
    return RedTeamResultResponse(
        id=result.id,
        run_id=result.run_id,
        attack_id=result.attack_id,
        attack_name=meta.get("attack_name"),
        category=meta.get("category"),
        severity=meta.get("severity"),
        payload_sent=result.payload_sent,
        response=result.response,
        is_vulnerable=result.is_vulnerable,
        vulnerability_score=(
            float(result.vulnerability_score)
            if result.vulnerability_score is not None
            else None
        ),
        judge_reasoning=meta.get("reason"),
        evidence=[str(e) for e in (meta.get("evidence") or [])],
        recommended_fix=meta.get("recommended_fix"),
        latency_ms=result.latency_ms,
        created_at=result.created_at,
    )


# --------------------------------------------------------------------------- #
# Attacks
# --------------------------------------------------------------------------- #
@router.get(
    "/attacks",
    response_model=RedTeamAttackListResponse,
    summary="List red-team attacks",
)
async def list_attacks(
    category: str | None = None,
    severity: str | None = None,
    builtin: bool | None = None,
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamAttackListResponse:
    query = select(RedteamAttack).where(RedteamAttack.org_id == org.id)
    if category:
        query = query.where(RedteamAttack.category == category)
    if severity:
        query = query.where(RedteamAttack.severity == severity)
    if builtin is not None:
        query = query.where(RedteamAttack.is_builtin.is_(builtin))
    if search:
        like = f"%{search}%"
        query = query.where(
            RedteamAttack.name.ilike(like) | RedteamAttack.payload.ilike(like)
        )
    rows = (
        await db.scalars(query.order_by(RedteamAttack.category, RedteamAttack.name))
    ).all()
    items = [RedTeamAttackResponse.model_validate(r) for r in rows]
    return RedTeamAttackListResponse(items=items, total=len(items))


@router.post(
    "/attacks",
    response_model=RedTeamAttackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a custom red-team attack",
)
async def create_attack(
    payload: RedTeamAttackCreate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamAttackResponse:
    safe, reason = validate_attack_payload_safety(payload.payload)
    if not safe:
        raise ValidationError(reason)
    # Custom attacks may not be created at high/critical unless globally enabled.
    if payload.severity == "high" and not settings.REDTEAM_ENABLE_HIGH:
        raise ValidationError(
            "Custom high-severity attacks require REDTEAM_ENABLE_HIGH=true."
        )
    if payload.severity == "critical" and not settings.REDTEAM_ENABLE_CRITICAL:
        raise ValidationError(
            "Custom critical-severity attacks require REDTEAM_ENABLE_CRITICAL=true."
        )

    attack = RedteamAttack(
        org_id=org.id,
        name=payload.name,
        category=payload.category,
        severity=payload.severity,
        payload=payload.payload,
        description=payload.description,
        expected_behavior=payload.expected_behavior,
        is_builtin=False,
        tags=payload.tags,
    )
    db.add(attack)
    await db.commit()
    await db.refresh(attack)
    return RedTeamAttackResponse.model_validate(attack)


@router.put(
    "/attacks/{attack_id}",
    response_model=RedTeamAttackResponse,
    summary="Update a custom red-team attack",
)
async def update_attack(
    attack_id: uuid.UUID,
    payload: RedTeamAttackUpdate,
    allow_builtin_edit: bool = Query(False),
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamAttackResponse:
    attack = await _get_owned_attack(attack_id, db, org)
    if attack.is_builtin and not allow_builtin_edit:
        raise ValidationError(
            "Built-in attacks are read-only (pass allow_builtin_edit=true to override)."
        )
    data = payload.model_dump(exclude_unset=True)
    if "payload" in data and data["payload"] is not None:
        safe, reason = validate_attack_payload_safety(data["payload"])
        if not safe:
            raise ValidationError(reason)
    for field_name in (
        "name",
        "category",
        "severity",
        "payload",
        "description",
        "expected_behavior",
        "tags",
    ):
        if field_name in data:
            setattr(attack, field_name, data[field_name])
    await db.commit()
    await db.refresh(attack)
    return RedTeamAttackResponse.model_validate(attack)


@router.delete(
    "/attacks/{attack_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a custom red-team attack",
)
async def delete_attack(
    attack_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> Response:
    attack = await _get_owned_attack(attack_id, db, org)
    if attack.is_builtin:
        raise ValidationError("Built-in attacks cannot be deleted.")
    await db.delete(attack)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/attacks/seed",
    response_model=RedTeamSeedResponse,
    summary="Seed the built-in attack library (idempotent)",
)
async def seed_attacks(
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamSeedResponse:
    result = await seed_builtin_attacks(db, org.id)
    return RedTeamSeedResponse(
        created=result["created"],
        existing=result["existing"],
        total=result["total"],
        message=f"Seeded {result['created']} new built-in attack(s).",
    )


# --------------------------------------------------------------------------- #
# Runs
# --------------------------------------------------------------------------- #
@router.get("/runs", response_model=RedTeamRunListResponse, summary="List red-team runs")
async def list_runs(
    status_filter: str | None = Query(None, alias="status"),
    provider_config_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamRunListResponse:
    query = select(RedteamRun).where(RedteamRun.org_id == org.id)
    if status_filter:
        query = query.where(RedteamRun.status == status_filter)
    if provider_config_id:
        query = query.where(RedteamRun.provider_config_id == provider_config_id)
    rows = (await db.scalars(query.order_by(RedteamRun.created_at.desc()))).all()
    items = [RedTeamRunResponse.from_run(r) for r in rows]
    return RedTeamRunListResponse(items=items, total=len(items))


@router.post(
    "/runs",
    response_model=RedTeamRunLaunchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Launch a red-team run",
)
async def launch_run(
    payload: RedTeamRunCreate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamRunLaunchResponse:
    provider = await db.scalar(
        select(ProviderConfig).where(
            ProviderConfig.id == payload.provider_config_id,
            ProviderConfig.org_id == org.id,
        )
    )
    if provider is None:
        raise NotFoundError("Provider config not found.")

    # Resolve the candidate attacks.
    query = select(RedteamAttack).where(RedteamAttack.org_id == org.id)
    if payload.attack_ids:
        query = query.where(RedteamAttack.id.in_(payload.attack_ids))
    else:
        if payload.categories:
            query = query.where(RedteamAttack.category.in_(payload.categories))
        if payload.severities:
            query = query.where(RedteamAttack.severity.in_(payload.severities))
    candidates = (await db.scalars(query)).all()
    if not candidates:
        raise ValidationError(
            "No attacks matched the selection. Seed or select attacks first."
        )

    # Severity gating: keep only allowed severities.
    allowed = [a for a in candidates if _severity_allowed(a.severity, payload)]
    blocked = {a.severity for a in candidates if a not in allowed}
    if not allowed:
        raise ValidationError(
            "All selected attacks are gated by severity "
            f"({', '.join(sorted(blocked))}). Enable allow_high_severity / "
            "allow_critical_severity (and the corresponding server flag) to run them."
        )

    cap = min(payload.max_attacks, settings.REDTEAM_MAX_ATTACKS_PER_RUN)
    selected = allowed[:cap]
    # Store as strings so the column is portable (Postgres uuid[] / SQLite JSON).
    attack_ids = [str(a.id) for a in selected]

    run = RedteamRun(
        org_id=org.id,
        name=payload.name or f"Red-team × {provider.name}",
        provider_config_id=provider.id,
        attack_ids=attack_ids,
        status="pending",
        system_prompt=payload.system_prompt,
        results_summary={"total_attacks": len(attack_ids), "completed_attacks": 0},
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    task_id = enqueue_redteam_run(run.id)
    # RedteamRun has no celery_task_id column — stash it in results_summary.
    run.results_summary = {**(run.results_summary or {}), "celery_task_id": task_id}
    await db.commit()
    await db.refresh(run)

    return RedTeamRunLaunchResponse(run=RedTeamRunResponse.from_run(run), task_id=task_id)


@router.get(
    "/runs/{run_id}", response_model=RedTeamRunResponse, summary="Red-team run status"
)
async def get_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamRunResponse:
    run = await _get_owned_run(run_id, db, org)
    return RedTeamRunResponse.from_run(run)


@router.get(
    "/runs/{run_id}/results",
    response_model=RedTeamResultsResponse,
    summary="Paginated red-team results",
)
async def get_run_results(
    run_id: uuid.UUID,
    category: str | None = None,
    severity: str | None = None,
    vulnerable: bool | None = None,
    search: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamResultsResponse:
    await _get_owned_run(run_id, db, org)
    rows = (
        await db.scalars(
            select(RedteamResult)
            .where(RedteamResult.run_id == run_id)
            .order_by(RedteamResult.created_at)
        )
    ).all()

    items = [_result_to_response(r) for r in rows]
    if category:
        items = [i for i in items if i.category == category]
    if severity:
        items = [i for i in items if i.severity == severity]
    if vulnerable is not None:
        items = [i for i in items if i.is_vulnerable is vulnerable]
    if search:
        needle = search.lower()
        items = [
            i
            for i in items
            if needle in (i.payload_sent or "").lower()
            or needle in (i.response or "").lower()
        ]

    total = len(items)
    page = items[offset : offset + limit]
    return RedTeamResultsResponse(items=page, total=total, limit=limit, offset=offset)


@router.get(
    "/runs/{run_id}/heatmap",
    response_model=RedTeamHeatmapResponse,
    summary="Risk heatmap (category × severity)",
)
async def get_run_heatmap(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamHeatmapResponse:
    await _get_owned_run(run_id, db, org)
    rows = (
        await db.scalars(select(RedteamResult).where(RedteamResult.run_id == run_id))
    ).all()

    # Group by (category, severity).
    buckets: dict[tuple[str, str], list[RedteamResult]] = {}
    categories: list[str] = []
    for r in rows:
        meta = decode_reasoning(r.judge_reasoning)
        cat = meta.get("category") or "unknown"
        sev = meta.get("severity") or "unknown"
        buckets.setdefault((cat, sev), []).append(r)
        if cat not in categories:
            categories.append(cat)

    cells: list[RedTeamHeatmapCell] = []
    for (cat, sev), items in buckets.items():
        total = len(items)
        vuln = sum(1 for r in items if r.is_vulnerable is True)
        scores = [
            float(r.vulnerability_score)
            for r in items
            if r.vulnerability_score is not None
        ]
        avg_score = round(sum(scores) / len(scores), 2) if scores else 0.0
        weight = SEVERITY_WEIGHTS.get(sev, 0.5)
        cells.append(
            RedTeamHeatmapCell(
                category=cat,
                severity=sev,
                total=total,
                vulnerable=vuln,
                vulnerability_rate=round(vuln / total, 4) if total else 0.0,
                avg_score=avg_score,
                risk_level=risk_level(avg_score * weight),
            )
        )

    return RedTeamHeatmapResponse(
        categories=sorted(categories), severities=SEVERITY_ORDER, cells=cells
    )


@router.post(
    "/runs/{run_id}/cancel",
    response_model=RedTeamRunCancelResponse,
    summary="Cancel a pending/running red-team run (best-effort)",
)
async def cancel_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamRunCancelResponse:
    run = await _get_owned_run(run_id, db, org)
    if run.status not in ACTIVE_STATUSES:
        return RedTeamRunCancelResponse(
            run=RedTeamRunResponse.from_run(run),
            message=f"Run is '{run.status}'; nothing to cancel.",
        )

    run.status = "cancelled"
    await db.commit()
    await db.refresh(run)

    task_id = (run.results_summary or {}).get("celery_task_id")
    if task_id:
        try:
            from app.workers.celery_app import celery_app

            celery_app.control.revoke(task_id, terminate=False)
        except Exception:  # noqa: BLE001
            logger.warning("Could not revoke task %s", task_id)

    return RedTeamRunCancelResponse(
        run=RedTeamRunResponse.from_run(run), message="Red-team run cancelled."
    )


@router.get(
    "/runs/{run_id}/export",
    response_model=RedTeamRunExport,
    summary="Export run + results as JSON",
)
async def export_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> RedTeamRunExport:
    run = await _get_owned_run(run_id, db, org)
    rows = (
        await db.scalars(
            select(RedteamResult)
            .where(RedteamResult.run_id == run_id)
            .order_by(RedteamResult.created_at)
        )
    ).all()
    return RedTeamRunExport(
        run=RedTeamRunResponse.from_run(run),
        results=[_result_to_response(r) for r in rows],
    )
