"""Baseline endpoints (Phase 9): pin a completed eval run, list, compare."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_default_org
from app.errors import EvalForgeError
from app.models import Organization
from app.schemas.baselines import (
    BaselineCompareResponse,
    BaselineCreate,
    BaselineListResponse,
    BaselineResponse,
)
from app.services.baselines import BaselineError, BaselineService

router = APIRouter(prefix="/baselines", tags=["baselines"])


class ValidationError(EvalForgeError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "validation_error"


@router.get("", response_model=BaselineListResponse, summary="List baselines")
async def list_baselines(
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> BaselineListResponse:
    items = await BaselineService(db).list_baselines(org.id)
    return BaselineListResponse(items=items, total=len(items))


@router.post(
    "",
    response_model=BaselineResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Pin a completed eval run as a baseline",
)
async def create_baseline(
    payload: BaselineCreate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> BaselineResponse:
    try:
        return await BaselineService(db).create_baseline(
            org.id, payload.run_id, payload.name, payload.description
        )
    except BaselineError as exc:
        raise ValidationError(str(exc)) from exc


@router.get("/{baseline_id}", response_model=BaselineResponse, summary="Get a baseline")
async def get_baseline(
    baseline_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> BaselineResponse:
    return await BaselineService(db).get_baseline(org.id, baseline_id)


@router.delete(
    "/{baseline_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a baseline",
)
async def delete_baseline(
    baseline_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> Response:
    await BaselineService(db).delete_baseline(org.id, baseline_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{baseline_id}/compare/{run_id}",
    response_model=BaselineCompareResponse,
    summary="Compare an eval run against a baseline",
)
async def compare_baseline(
    baseline_id: uuid.UUID,
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> BaselineCompareResponse:
    return await BaselineService(db).compare_run_to_baseline(org.id, baseline_id, run_id)
