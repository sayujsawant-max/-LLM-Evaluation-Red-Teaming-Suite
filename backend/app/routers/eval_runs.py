"""Evaluation run lifecycle: launch, monitor, fetch results, cancel, export.

Launching creates a ``pending`` run and enqueues a Celery task (via
``enqueue_eval_run``) that drives the :class:`EvalEngine`. The eval engine calls
the configured provider through the encrypted provider config — raw keys are
never returned or logged.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_default_org
from app.errors import NotFoundError
from app.logging_config import get_logger
from app.models import (
    Dataset,
    DatasetRow,
    EvalResult,
    EvalRun,
    EvalSuite,
    Organization,
    ProviderConfig,
)
from app.schemas.eval_runs import (
    EvalFailureItem,
    EvalFailuresResponse,
    EvalFailuresSummary,
    EvalResultResponse,
    EvalResultsResponse,
    EvalRunCancelResponse,
    EvalRunCreate,
    EvalRunExport,
    EvalRunLaunchResponse,
    EvalRunListResponse,
    EvalRunResponse,
)
from app.services.failure_explorer import project_failure, summarize_failures
from app.workers.eval_tasks import enqueue_eval_run

logger = get_logger("evalforge.eval_runs")

router = APIRouter(prefix="/eval-runs", tags=["eval-runs"])

ACTIVE_STATUSES = ("pending", "running")
_TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})
# SSE stream pacing; bounded so a stuck run can't hold a connection forever.
STREAM_INTERVAL_SECONDS = 2.0
STREAM_MAX_TICKS = 900  # ~30 min ceiling


async def _get_owned_run(
    run_id: uuid.UUID, db: AsyncSession, org: Organization
) -> EvalRun:
    run = await db.scalar(
        select(EvalRun).where(EvalRun.id == run_id, EvalRun.org_id == org.id)
    )
    if run is None:
        raise NotFoundError("Eval run not found.")
    return run


@router.get("", response_model=EvalRunListResponse, summary="List eval runs")
async def list_eval_runs(
    status_filter: str | None = Query(None, alias="status"),
    dataset_id: uuid.UUID | None = None,
    provider_config_id: uuid.UUID | None = None,
    suite_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalRunListResponse:
    query = select(EvalRun).where(EvalRun.org_id == org.id)
    if status_filter:
        query = query.where(EvalRun.status == status_filter)
    if dataset_id:
        query = query.where(EvalRun.dataset_id == dataset_id)
    if provider_config_id:
        query = query.where(EvalRun.provider_config_id == provider_config_id)
    if suite_id:
        query = query.where(EvalRun.suite_id == suite_id)
    rows = (await db.scalars(query.order_by(EvalRun.created_at.desc()))).all()
    items = [EvalRunResponse.model_validate(r) for r in rows]
    return EvalRunListResponse(items=items, total=len(items))


@router.post(
    "",
    response_model=EvalRunLaunchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Launch an eval run",
)
async def launch_eval_run(
    payload: EvalRunCreate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalRunLaunchResponse:
    suite = await db.scalar(
        select(EvalSuite).where(
            EvalSuite.id == payload.suite_id, EvalSuite.org_id == org.id
        )
    )
    if suite is None:
        raise NotFoundError("Eval suite not found.")

    dataset = await db.scalar(
        select(Dataset).where(Dataset.id == payload.dataset_id, Dataset.org_id == org.id)
    )
    if dataset is None:
        raise NotFoundError("Dataset not found.")

    provider = await db.scalar(
        select(ProviderConfig).where(
            ProviderConfig.id == payload.provider_config_id,
            ProviderConfig.org_id == org.id,
        )
    )
    if provider is None:
        raise NotFoundError("Provider config not found.")

    total_rows = dataset.row_count
    if total_rows is None:
        total_rows = await db.scalar(
            select(func.count())
            .select_from(DatasetRow)
            .where(DatasetRow.dataset_id == dataset.id)
        )

    run = EvalRun(
        org_id=org.id,
        name=payload.name or f"{suite.name} × {dataset.name}",
        suite_id=suite.id,
        dataset_id=dataset.id,
        provider_config_id=provider.id,
        status="pending",
        triggered_by=payload.triggered_by,
        total_rows=total_rows or 0,
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    task_id = enqueue_eval_run(run.id)
    run.celery_task_id = task_id
    await db.commit()
    await db.refresh(run)

    return EvalRunLaunchResponse(run=EvalRunResponse.model_validate(run), task_id=task_id)


@router.get("/{run_id}", response_model=EvalRunResponse, summary="Eval run status")
async def get_eval_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalRunResponse:
    run = await _get_owned_run(run_id, db, org)
    return EvalRunResponse.model_validate(run)


@router.get("/{run_id}/stream", summary="Stream eval run status (SSE)")
async def stream_eval_run(
    run_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> StreamingResponse:
    """Server-Sent Events stream of run status until it reaches a terminal state.

    Emits a ``data:`` line with the full run payload whenever it changes, then
    closes when the run is completed/failed/cancelled (or the client
    disconnects). Lets the UI show live progress without polling.
    """
    await _get_owned_run(run_id, db, org)  # auth + existence up front

    async def event_stream() -> AsyncGenerator[str, None]:
        last_payload: str | None = None
        for _ in range(STREAM_MAX_TICKS):
            if await request.is_disconnected():
                break
            # Drop identity-map caches so we observe the worker's commits.
            db.expire_all()
            current = await db.scalar(select(EvalRun).where(EvalRun.id == run_id))
            if current is None:
                break
            payload = EvalRunResponse.model_validate(current).model_dump_json()
            if payload != last_payload:
                yield f"data: {payload}\n\n"
                last_payload = payload
            if current.status in _TERMINAL_STATUSES:
                break
            await asyncio.sleep(STREAM_INTERVAL_SECONDS)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get(
    "/{run_id}/results",
    response_model=EvalResultsResponse,
    summary="Paginated per-row results",
)
async def get_eval_run_results(
    run_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    flagged: bool | None = None,
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalResultsResponse:
    await _get_owned_run(run_id, db, org)

    base = select(EvalResult).where(EvalResult.run_id == run_id)
    if flagged is not None:
        base = base.where(EvalResult.flagged.is_(flagged))
    if search:
        like = f"%{search}%"
        base = base.where(
            EvalResult.input.ilike(like) | EvalResult.actual_output.ilike(like)
        )

    total = await db.scalar(select(func.count()).select_from(base.subquery()))
    page = (
        await db.scalars(base.order_by(EvalResult.row_index).limit(limit).offset(offset))
    ).all()
    return EvalResultsResponse(
        items=[EvalResultResponse.model_validate(r) for r in page],
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{run_id}/failures",
    response_model=EvalFailuresResponse,
    summary="Flagged/failed rows with severity (failure explorer)",
)
async def get_eval_run_failures(
    run_id: uuid.UUID,
    metric: str | None = Query(None),
    severity: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalFailuresResponse:
    await _get_owned_run(run_id, db, org)

    rows = (
        await db.scalars(
            select(EvalResult)
            .where(EvalResult.run_id == run_id, EvalResult.flagged.is_(True))
            .order_by(EvalResult.row_index)
        )
    ).all()

    projected = [project_failure(r) for r in rows]
    summary = EvalFailuresSummary(**summarize_failures(projected))

    filtered = projected
    if metric:
        filtered = [p for p in filtered if metric in p["failed_metrics"]]
    if severity:
        filtered = [p for p in filtered if p["severity"] == severity]
    if search:
        needle = search.lower()
        filtered = [p for p in filtered if needle in p["_search"]]

    total = len(filtered)
    page = filtered[offset : offset + limit]
    items = [
        EvalFailureItem(**{k: v for k, v in p.items() if not k.startswith("_")})
        for p in page
    ]
    return EvalFailuresResponse(
        items=items, total=total, limit=limit, offset=offset, summary=summary
    )


@router.get(
    "/{run_id}/results/{result_id}",
    response_model=EvalResultResponse,
    summary="Single result (trace)",
)
async def get_eval_result(
    run_id: uuid.UUID,
    result_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalResultResponse:
    await _get_owned_run(run_id, db, org)
    result = await db.scalar(
        select(EvalResult).where(EvalResult.id == result_id, EvalResult.run_id == run_id)
    )
    if result is None:
        raise NotFoundError("Eval result not found.")
    return EvalResultResponse.model_validate(result)


@router.post(
    "/{run_id}/cancel",
    response_model=EvalRunCancelResponse,
    summary="Cancel a pending/running eval run (best-effort)",
)
async def cancel_eval_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalRunCancelResponse:
    run = await _get_owned_run(run_id, db, org)
    if run.status not in ACTIVE_STATUSES:
        return EvalRunCancelResponse(
            run=EvalRunResponse.model_validate(run),
            message=f"Run is '{run.status}'; nothing to cancel.",
        )

    run.status = "cancelled"
    await db.commit()
    await db.refresh(run)

    # Best-effort task revoke; never fail the request if the broker is down.
    if run.celery_task_id:
        try:
            from app.workers.celery_app import celery_app

            celery_app.control.revoke(run.celery_task_id, terminate=False)
        except Exception:  # noqa: BLE001
            logger.warning("Could not revoke task %s", run.celery_task_id)

    return EvalRunCancelResponse(
        run=EvalRunResponse.model_validate(run), message="Eval run cancelled."
    )


@router.get(
    "/{run_id}/export",
    response_model=EvalRunExport,
    summary="Export run + results as JSON",
)
async def export_eval_run(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalRunExport:
    run = await _get_owned_run(run_id, db, org)
    results = (
        await db.scalars(
            select(EvalResult)
            .where(EvalResult.run_id == run_id)
            .order_by(EvalResult.row_index)
        )
    ).all()
    return EvalRunExport(
        run=EvalRunResponse.model_validate(run),
        results=[EvalResultResponse.model_validate(r) for r in results],
    )
