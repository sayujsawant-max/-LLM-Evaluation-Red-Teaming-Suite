"""Shared FastAPI dependencies.

Phase 2 still has no authentication. Until Supabase JWT auth lands, the API
operates against a single default local organization. ``get_default_org``
fetches it (creating it on first use) so writes have an ``org_id`` to attach to.
"""

from __future__ import annotations

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Organization

DEFAULT_ORG_SLUG = "local-dev"
DEFAULT_ORG_NAME = "Local Dev"


async def get_default_org(db: AsyncSession = Depends(get_db)) -> Organization:
    """Return the default local org, creating it if it does not yet exist."""
    org = await db.scalar(
        select(Organization).where(Organization.slug == DEFAULT_ORG_SLUG)
    )
    if org is None:
        org = Organization(name=DEFAULT_ORG_NAME, slug=DEFAULT_ORG_SLUG, plan="free")
        db.add(org)
        await db.commit()
        await db.refresh(org)
    return org
