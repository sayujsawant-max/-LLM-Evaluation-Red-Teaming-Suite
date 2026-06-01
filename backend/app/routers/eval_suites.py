"""Evaluation suite CRUD.

A suite is a named set of metric names + per-metric thresholds (``metric_config``)
and an optional system prompt. Eval runs reference a suite. Phase 4 supports the
three deterministic metrics: ``latency``, ``cost``, ``answer_relevance``.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_default_org
from app.errors import NotFoundError
from app.models import EvalSuite, Organization
from app.schemas.eval_suites import (
    EvalSuiteCreate,
    EvalSuiteListResponse,
    EvalSuiteResponse,
    EvalSuiteUpdate,
)

router = APIRouter(prefix="/eval-suites", tags=["eval-suites"])


async def _get_owned(
    suite_id: uuid.UUID, db: AsyncSession, org: Organization
) -> EvalSuite:
    suite = await db.scalar(
        select(EvalSuite).where(EvalSuite.id == suite_id, EvalSuite.org_id == org.id)
    )
    if suite is None:
        raise NotFoundError("Eval suite not found.")
    return suite


@router.get("", response_model=EvalSuiteListResponse, summary="List eval suites")
async def list_eval_suites(
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalSuiteListResponse:
    rows = (
        await db.scalars(
            select(EvalSuite)
            .where(EvalSuite.org_id == org.id)
            .order_by(EvalSuite.created_at.desc())
        )
    ).all()
    items = [EvalSuiteResponse.model_validate(r) for r in rows]
    return EvalSuiteListResponse(items=items, total=len(items))


@router.post(
    "",
    response_model=EvalSuiteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an eval suite",
)
async def create_eval_suite(
    payload: EvalSuiteCreate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalSuiteResponse:
    suite = EvalSuite(
        org_id=org.id,
        name=payload.name,
        description=payload.description,
        metrics=payload.metrics,
        metric_config=payload.metric_config,
        system_prompt=payload.system_prompt,
        tags=payload.tags,
    )
    db.add(suite)
    await db.commit()
    await db.refresh(suite)
    return EvalSuiteResponse.model_validate(suite)


@router.get("/{suite_id}", response_model=EvalSuiteResponse, summary="Get an eval suite")
async def get_eval_suite(
    suite_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalSuiteResponse:
    suite = await _get_owned(suite_id, db, org)
    return EvalSuiteResponse.model_validate(suite)


@router.put(
    "/{suite_id}", response_model=EvalSuiteResponse, summary="Update an eval suite"
)
async def update_eval_suite(
    suite_id: uuid.UUID,
    payload: EvalSuiteUpdate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> EvalSuiteResponse:
    suite = await _get_owned(suite_id, db, org)
    data = payload.model_dump(exclude_unset=True)
    for field_name in (
        "name",
        "description",
        "metrics",
        "metric_config",
        "system_prompt",
        "tags",
    ):
        if field_name in data:
            setattr(suite, field_name, data[field_name])
    await db.commit()
    await db.refresh(suite)
    return EvalSuiteResponse.model_validate(suite)


@router.delete(
    "/{suite_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete an eval suite",
)
async def delete_eval_suite(
    suite_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> Response:
    suite = await _get_owned(suite_id, db, org)
    await db.delete(suite)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
