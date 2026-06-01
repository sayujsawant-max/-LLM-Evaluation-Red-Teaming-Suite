"""Provider config CRUD + connection testing.

Provider API keys are encrypted at rest (AES-256-GCM) and never returned in any
response — only a masked hint is exposed. Connection tests decrypt the key in
memory, call the provider via litellm, and return a sanitized result.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_default_org
from app.errors import NotFoundError
from app.models import Organization, ProviderConfig
from app.schemas.providers import (
    ProviderCreate,
    ProviderListResponse,
    ProviderResponse,
    ProviderTestRequest,
    ProviderTestResponse,
    ProviderUpdate,
)
from app.services.encryption import decrypt_secret, encrypt_secret, mask_secret
from app.services.llm_client import LLMClient

router = APIRouter(prefix="/providers", tags=["providers"])

# Module-level client so tests can patch its method easily.
llm_client = LLMClient()


def _to_response(cfg: ProviderConfig) -> ProviderResponse:
    """Build a safe response, masking the decrypted key (never the raw key)."""
    masked: str | None = None
    if cfg.encrypted_key:
        try:
            masked = mask_secret(decrypt_secret(cfg.encrypted_key))
        except Exception:
            # Wrong key / corrupted data: show a placeholder, never raise.
            masked = "****"
    return ProviderResponse(
        id=cfg.id,
        name=cfg.name,
        provider=cfg.provider,
        model=cfg.model,
        endpoint_url=cfg.endpoint_url,
        masked_key=masked,
        default_params=cfg.default_params or {},
        is_active=cfg.is_active,
        created_at=cfg.created_at,
    )


async def _get_owned(
    provider_id: uuid.UUID, db: AsyncSession, org: Organization
) -> ProviderConfig:
    cfg = await db.scalar(
        select(ProviderConfig).where(
            ProviderConfig.id == provider_id,
            ProviderConfig.org_id == org.id,
        )
    )
    if cfg is None:
        raise NotFoundError("Provider config not found.")
    return cfg


@router.get("", response_model=ProviderListResponse, summary="List provider configs")
async def list_providers(
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ProviderListResponse:
    rows = (
        await db.scalars(
            select(ProviderConfig)
            .where(ProviderConfig.org_id == org.id)
            .order_by(ProviderConfig.created_at.desc())
        )
    ).all()
    items = [_to_response(r) for r in rows]
    return ProviderListResponse(items=items, total=len(items))


@router.post(
    "",
    response_model=ProviderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a provider config",
)
async def create_provider(
    payload: ProviderCreate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ProviderResponse:
    cfg = ProviderConfig(
        org_id=org.id,
        name=payload.name,
        provider=payload.provider.value,
        model=payload.model,
        endpoint_url=payload.endpoint_url,
        encrypted_key=encrypt_secret(payload.api_key) if payload.api_key else None,
        default_params=payload.default_params,
        is_active=payload.is_active,
    )
    db.add(cfg)
    await db.commit()
    await db.refresh(cfg)
    return _to_response(cfg)


@router.get(
    "/{provider_id}", response_model=ProviderResponse, summary="Get a provider config"
)
async def get_provider(
    provider_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ProviderResponse:
    cfg = await _get_owned(provider_id, db, org)
    return _to_response(cfg)


@router.put(
    "/{provider_id}", response_model=ProviderResponse, summary="Update a provider config"
)
async def update_provider(
    provider_id: uuid.UUID,
    payload: ProviderUpdate,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ProviderResponse:
    cfg = await _get_owned(provider_id, db, org)
    data = payload.model_dump(exclude_unset=True)

    # Handle the API key explicitly so an omitted key preserves the existing one.
    if "api_key" in data:
        api_key = data.pop("api_key")
        if api_key:
            cfg.encrypted_key = encrypt_secret(api_key)
        else:
            # Explicit empty string clears the stored key.
            cfg.encrypted_key = None

    if "provider" in data and data["provider"] is not None:
        cfg.provider = data.pop("provider").value
    for field in ("name", "model", "endpoint_url", "default_params", "is_active"):
        if field in data and data[field] is not None:
            setattr(cfg, field, data[field])

    await db.commit()
    await db.refresh(cfg)
    return _to_response(cfg)


@router.delete(
    "/{provider_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a provider config",
)
async def delete_provider(
    provider_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> Response:
    cfg = await _get_owned(provider_id, db, org)
    await db.delete(cfg)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{provider_id}/test",
    response_model=ProviderTestResponse,
    summary="Test a provider connection",
)
async def test_provider(
    provider_id: uuid.UUID,
    payload: ProviderTestRequest | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ProviderTestResponse:
    cfg = await _get_owned(provider_id, db, org)

    api_key: str | None = None
    if cfg.encrypted_key:
        api_key = decrypt_secret(cfg.encrypted_key)

    result = await llm_client.test_provider_connection(
        provider=cfg.provider,
        model=cfg.model,
        api_key=api_key,
        endpoint_url=cfg.endpoint_url,
        default_params=cfg.default_params or {},
        prompt=payload.prompt if payload else None,
    )
    return ProviderTestResponse(**result.__dict__)
