"""Shared FastAPI dependencies (auth-aware as of Phase 12).

In ``AUTH_MODE=local`` (default) the API operates against a single default org
and user — local dev and tests need no tokens. In ``AUTH_MODE=jwt`` a validated
token's claims resolve (and create on first use) the org/user that requests are
scoped to.

``get_default_org`` is kept as an alias of :func:`get_current_org` so the many
existing routers continue to work unchanged.
"""

from __future__ import annotations

import uuid

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import Principal, resolve_principal
from app.config import settings
from app.database import get_db
from app.models import Organization, User

# Backwards-compatible constants (still referenced by some tests/tools).
DEFAULT_ORG_SLUG = settings.DEFAULT_ORG_SLUG
DEFAULT_ORG_NAME = settings.DEFAULT_ORG_NAME


async def _get_or_create_org(db: AsyncSession, slug: str, name: str) -> Organization:
    org = await db.scalar(select(Organization).where(Organization.slug == slug))
    if org is None:
        org = Organization(name=name, slug=slug, plan="free")
        db.add(org)
        await db.commit()
        await db.refresh(org)
    return org


async def _get_or_create_user(db: AsyncSession, email: str, org_id: uuid.UUID) -> User:
    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, org_id=org_id, display_name=email.split("@")[0])
        db.add(user)
        await db.commit()
        await db.refresh(user)
    return user


async def get_current_org(
    request: Request, db: AsyncSession = Depends(get_db)
) -> Organization:
    """Resolve the org for this request (auth-aware, with local fallback)."""
    principal: Principal | None = resolve_principal(request)
    if principal is not None and principal.org_slug:
        org = await _get_or_create_org(
            db, principal.org_slug, principal.org_name or principal.org_slug
        )
    else:
        org = await _get_or_create_org(
            db, settings.DEFAULT_ORG_SLUG, settings.DEFAULT_ORG_NAME
        )
    # Stash for downstream use without re-resolving.
    request.state.org = org
    return org


# Backwards-compatible alias used throughout the existing routers.
get_default_org = get_current_org


async def get_current_org_id(
    org: Organization = Depends(get_current_org),
) -> uuid.UUID:
    return org.id


async def get_current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    """Resolve (and create on first use) the current user."""
    principal: Principal | None = resolve_principal(request)
    email = principal.email if principal else settings.DEFAULT_USER_EMAIL
    org = await get_current_org(request, db)
    return await _get_or_create_user(db, email, org.id)


async def get_current_user_id(
    user: User = Depends(get_current_user),
) -> uuid.UUID:
    return user.id
