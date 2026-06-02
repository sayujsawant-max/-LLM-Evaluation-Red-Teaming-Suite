"""Maintenance helpers (Phase 12).

Report artifacts may carry an ``expires_at``; this module deletes expired ones
(rows + rendered files). It's a safe no-op when nothing has expired and can be
driven manually (endpoint / CLI) — no Celery beat required.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ReportArtifact
from app.services import report_storage


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


async def cleanup_expired_reports(
    db: AsyncSession, org_id: uuid.UUID | None = None
) -> int:
    """Delete report artifacts whose ``expires_at`` is in the past.

    If ``org_id`` is given, only that org's reports are considered. Returns the
    number of reports deleted.
    """
    query = select(ReportArtifact).where(ReportArtifact.expires_at.is_not(None))
    if org_id is not None:
        query = query.where(ReportArtifact.org_id == org_id)
    artifacts = (await db.scalars(query)).all()

    now = datetime.now(UTC)
    deleted = 0
    for artifact in artifacts:
        if artifact.expires_at is None or _aware(artifact.expires_at) > now:
            continue
        report_storage.delete_report_files(artifact.storage_paths or {})
        await db.delete(artifact)
        deleted += 1
    if deleted:
        await db.commit()
    return deleted
