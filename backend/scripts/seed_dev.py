"""Seed a default local organization + user for development.

Phase 1 has no auth yet, so the rest of the app assumes a single local org/user
exists. Run this once after applying migrations:

    python -m scripts.seed_dev

It is idempotent — re-running it does nothing if the seed rows already exist.
A future phase replaces this with real Supabase JWT auth + per-org isolation.
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models import Organization, User

DEFAULT_ORG_SLUG = "local-dev"
DEFAULT_USER_EMAIL = "dev@evalforge.local"


async def seed() -> None:
    async with AsyncSessionLocal() as session:
        existing = await session.scalar(
            select(Organization).where(Organization.slug == DEFAULT_ORG_SLUG)
        )
        if existing is not None:
            print(f"Seed already present (org '{DEFAULT_ORG_SLUG}'). Nothing to do.")
            return

        org = Organization(name="Local Dev", slug=DEFAULT_ORG_SLUG, plan="free")
        session.add(org)
        await session.flush()  # populate org.id

        user = User(
            org_id=org.id,
            email=DEFAULT_USER_EMAIL,
            display_name="Local Developer",
            role="owner",
        )
        session.add(user)
        await session.commit()
        print(f"Seeded org '{org.slug}' and user '{user.email}'.")


if __name__ == "__main__":
    asyncio.run(seed())
