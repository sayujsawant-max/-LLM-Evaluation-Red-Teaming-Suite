"""Synthetic dataset generation endpoints (Phase 10).

Create generation jobs, poll status, preview/edit/delete generated rows, then
save the result as a normal dataset (``is_synthetic=true``). Generation runs on
the Celery worker; LLM calls are mocked in tests so the suite runs offline.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_default_org
from app.errors import EvalForgeError, NotFoundError
from app.logging_config import get_logger
from app.models import Organization, ProviderConfig, SyntheticGeneration
from app.schemas.synthetic import (
    SyntheticGenerationCancelResponse,
    SyntheticGenerationCreate,
    SyntheticGenerationListResponse,
    SyntheticGenerationPreviewResponse,
    SyntheticGenerationResponse,
    SyntheticGenerationRowsUpdate,
    SyntheticGenerationSaveRequest,
    SyntheticGenerationSaveResponse,
)
from app.services.synthetic_generator import SyntheticDatasetGenerator

logger = get_logger("evalforge.synthetic")

router = APIRouter(prefix="/synthetic", tags=["synthetic"])

ACTIVE_STATUSES = ("pending", "running")


class ValidationError(EvalForgeError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "validation_error"


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
async def _get_owned(
    generation_id: uuid.UUID, db: AsyncSession, org: Organization
) -> SyntheticGeneration:
    gen = await db.scalar(
        select(SyntheticGeneration).where(
            SyntheticGeneration.id == generation_id,
            SyntheticGeneration.org_id == org.id,
        )
    )
    if gen is None:
        raise NotFoundError("Synthetic generation not found.")
    return gen


def _preview(gen: SyntheticGeneration) -> SyntheticGenerationPreviewResponse:
    resp = SyntheticGenerationResponse.from_model(gen)
    return SyntheticGenerationPreviewResponse(
        generation_id=gen.id,
        rows=resp.preview_rows,
        issues=resp.issues,
        generated_count=gen.generated_count or 0,
        valid_count=gen.valid_count or 0,
        duplicate_count=gen.duplicate_count or 0,
        issue_count=gen.issue_count or 0,
    )


# --------------------------------------------------------------------------- #
# Generation jobs
# --------------------------------------------------------------------------- #
@router.get(
    "/generations",
    response_model=SyntheticGenerationListResponse,
    summary="List synthetic generation jobs",
)
async def list_generations(
    status_filter: str | None = Query(None, alias="status"),
    dataset_type: str | None = None,
    domain: str | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> SyntheticGenerationListResponse:
    query = select(SyntheticGeneration).where(SyntheticGeneration.org_id == org.id)
    if status_filter:
        query = query.where(SyntheticGeneration.status == status_filter)
    if dataset_type:
        query = query.where(SyntheticGeneration.dataset_type == dataset_type)
    if domain:
        query = query.where(SyntheticGeneration.domain == domain)
    rows = (await db.scalars(query.order_by(SyntheticGeneration.created_at.desc()))).all()
    items = [SyntheticGenerationResponse.from_model(r) for r in rows]
    return SyntheticGenerationListResponse(items=items, total=len(items))


@router.post(
    "/generations",
    response_model=SyntheticGenerationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create + enqueue a synthetic generation job",
)
async def create_generation(
    payload: SyntheticGenerationCreate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> SyntheticGenerationResponse:
    provider = await db.scalar(
        select(ProviderConfig).where(
            ProviderConfig.id == payload.provider_config_id,
            ProviderConfig.org_id == org.id,
        )
    )
    if provider is None:
        raise NotFoundError("Provider config not found.")

    generator = SyntheticDatasetGenerator(db)
    return await generator.start_generation(payload, org.id, created_by=None)


@router.get(
    "/generations/{generation_id}",
    response_model=SyntheticGenerationResponse,
    summary="Get a synthetic generation job",
)
async def get_generation(
    generation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> SyntheticGenerationResponse:
    gen = await _get_owned(generation_id, db, org)
    return SyntheticGenerationResponse.from_model(gen)


@router.get(
    "/generations/{generation_id}/preview",
    response_model=SyntheticGenerationPreviewResponse,
    summary="Preview generated rows + validation issues",
)
async def preview_generation(
    generation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> SyntheticGenerationPreviewResponse:
    gen = await _get_owned(generation_id, db, org)
    return _preview(gen)


@router.put(
    "/generations/{generation_id}/rows",
    response_model=SyntheticGenerationPreviewResponse,
    summary="Replace/edit generated rows (revalidate + dedupe)",
)
async def update_generation_rows(
    generation_id: uuid.UUID,
    payload: SyntheticGenerationRowsUpdate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> SyntheticGenerationPreviewResponse:
    gen = await _get_owned(generation_id, db, org)
    if gen.status == "saved":
        raise ValidationError("Cannot edit rows after the generation is saved.")
    rows = [r.model_dump() for r in payload.rows]
    gen = await SyntheticDatasetGenerator(db).revalidate_rows(gen, rows)
    return _preview(gen)


@router.delete(
    "/generations/{generation_id}/rows/{temp_id}",
    response_model=SyntheticGenerationPreviewResponse,
    summary="Delete a single generated row before saving",
)
async def delete_generation_row(
    generation_id: uuid.UUID,
    temp_id: str,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> SyntheticGenerationPreviewResponse:
    gen = await _get_owned(generation_id, db, org)
    if gen.status == "saved":
        raise ValidationError("Cannot edit rows after the generation is saved.")
    remaining = [r for r in (gen.generated_rows or []) if r.get("temp_id") != temp_id]
    gen = await SyntheticDatasetGenerator(db).revalidate_rows(gen, remaining)
    return _preview(gen)


@router.post(
    "/generations/{generation_id}/save",
    response_model=SyntheticGenerationSaveResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save generated rows as a dataset (is_synthetic=true)",
)
async def save_generation(
    generation_id: uuid.UUID,
    payload: SyntheticGenerationSaveRequest,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> SyntheticGenerationSaveResponse:
    await _get_owned(generation_id, db, org)
    try:
        dataset = await SyntheticDatasetGenerator(db).save_generation_as_dataset(
            generation_id, payload
        )
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    return SyntheticGenerationSaveResponse(
        dataset=dataset, message="Synthetic dataset saved."
    )


@router.post(
    "/generations/{generation_id}/cancel",
    response_model=SyntheticGenerationCancelResponse,
    summary="Cancel a pending/running generation (best-effort)",
)
async def cancel_generation(
    generation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> SyntheticGenerationCancelResponse:
    gen = await _get_owned(generation_id, db, org)
    if gen.status not in ACTIVE_STATUSES:
        return SyntheticGenerationCancelResponse(
            generation=SyntheticGenerationResponse.from_model(gen),
            message=f"Generation is '{gen.status}'; nothing to cancel.",
        )

    gen.status = "cancelled"
    await db.commit()
    await db.refresh(gen)

    if gen.celery_task_id:
        try:
            from app.workers.celery_app import celery_app

            celery_app.control.revoke(gen.celery_task_id, terminate=False)
        except Exception:  # noqa: BLE001
            logger.warning("Could not revoke task %s", gen.celery_task_id)

    return SyntheticGenerationCancelResponse(
        generation=SyntheticGenerationResponse.from_model(gen),
        message="Synthetic generation cancelled.",
    )


@router.delete(
    "/generations/{generation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a generation (only if not saved)",
)
async def delete_generation(
    generation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> Response:
    gen = await _get_owned(generation_id, db, org)
    if gen.status == "saved" or gen.dataset_id is not None:
        raise ValidationError(
            "This generation has been saved as a dataset; delete the dataset "
            "separately instead."
        )
    await db.delete(gen)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
