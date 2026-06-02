"""CI gate endpoints (Phase 9): CRUD + threshold/regression checks."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_default_org
from app.errors import EvalForgeError
from app.models import Organization
from app.schemas.ci_gates import (
    CIGateCheckBody,
    CIGateCheckRequest,
    CIGateCheckResponse,
    CIGateCreate,
    CIGateListResponse,
    CIGateResponse,
    CIGateUpdate,
)
from app.services.ci_gates import CIGateError, CIGateService

router = APIRouter(prefix="/ci-gates", tags=["ci-gates"])


class ValidationError(EvalForgeError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "validation_error"


@router.get("", response_model=CIGateListResponse, summary="List CI gates")
async def list_gates(
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> CIGateListResponse:
    items = await CIGateService(db).list_gates(org.id)
    return CIGateListResponse(items=items, total=len(items))


@router.post(
    "",
    response_model=CIGateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a CI gate",
)
async def create_gate(
    payload: CIGateCreate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> CIGateResponse:
    return await CIGateService(db).create_gate(org.id, payload)


@router.get("/{gate_id}", response_model=CIGateResponse, summary="Get a CI gate")
async def get_gate(
    gate_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> CIGateResponse:
    return await CIGateService(db).get_gate(org.id, gate_id)


@router.put("/{gate_id}", response_model=CIGateResponse, summary="Update a CI gate")
async def update_gate(
    gate_id: uuid.UUID,
    payload: CIGateUpdate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> CIGateResponse:
    return await CIGateService(db).update_gate(org.id, gate_id, payload)


@router.delete(
    "/{gate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a CI gate",
)
async def delete_gate(
    gate_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> Response:
    await CIGateService(db).delete_gate(org.id, gate_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{gate_id}/check",
    response_model=CIGateCheckResponse,
    summary="Check an eval run against a gate",
)
async def check_gate(
    gate_id: uuid.UUID,
    payload: CIGateCheckRequest,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> CIGateCheckResponse:
    try:
        return await CIGateService(db).check_gate(org.id, gate_id, payload.run_id)
    except CIGateError as exc:
        raise ValidationError(str(exc)) from exc


@router.post(
    "/check",
    response_model=CIGateCheckResponse,
    summary="Check a gate by id (convenience endpoint for the CLI)",
)
async def check_gate_convenience(
    payload: CIGateCheckBody,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> CIGateCheckResponse:
    try:
        return await CIGateService(db).check_gate(org.id, payload.gate_id, payload.run_id)
    except CIGateError as exc:
        raise ValidationError(str(exc)) from exc
