"""Celery tasks for asynchronous eval execution.

The Celery task is a thin synchronous wrapper that drives the async
:class:`~app.services.eval_engine.EvalEngine` with its own database session
(Celery workers must not share the request-scoped session).

``enqueue_eval_run`` is the single entry point the API uses to schedule a run;
tests patch it so no broker/Redis is required.
"""

from __future__ import annotations

import asyncio
import uuid

from app.config import settings
from app.database import AsyncSessionLocal
from app.logging_config import get_logger
from app.services.cleanup import cleanup_expired_reports
from app.services.eval_engine import EvalEngine
from app.services.redteam_engine import RedTeamEngine
from app.services.synthetic_generator import SyntheticDatasetGenerator
from app.workers.celery_app import celery_app

logger = get_logger("evalforge.eval_tasks")


async def _run(run_id: uuid.UUID) -> None:
    async with AsyncSessionLocal() as db:
        await EvalEngine(db).run_eval_run(run_id)


async def _run_redteam(run_id: uuid.UUID) -> None:
    async with AsyncSessionLocal() as db:
        await RedTeamEngine(db).run_redteam_run(run_id)


async def _run_synthetic(generation_id: uuid.UUID) -> None:
    async with AsyncSessionLocal() as db:
        await SyntheticDatasetGenerator(db).run_generation(generation_id)


async def _cleanup_reports() -> int:
    async with AsyncSessionLocal() as db:
        return await cleanup_expired_reports(db)


@celery_app.task(name="evalforge.run_eval_job", bind=True, max_retries=0)
def run_eval_job(self, run_id: str) -> str:  # noqa: ANN001 - Celery self
    """Process an eval run end-to-end. ``run_id`` is a UUID string."""
    logger.info("Worker picked up eval run %s", run_id)
    asyncio.run(_run(uuid.UUID(run_id)))
    return run_id


@celery_app.task(name="evalforge.run_redteam_job", bind=True, max_retries=0)
def run_redteam_job(self, redteam_run_id: str) -> str:  # noqa: ANN001 - Celery self
    """Process a red-team run end-to-end. ``redteam_run_id`` is a UUID string."""
    logger.info("Worker picked up red-team run %s", redteam_run_id)
    asyncio.run(_run_redteam(uuid.UUID(redteam_run_id)))
    return redteam_run_id


@celery_app.task(
    name="evalforge.run_synthetic_generation_job",
    bind=True,
    max_retries=0,
    # Bound a hung provider: the generation budget plus a small margin for
    # parsing/validation/DB work. On breach the worker raises
    # SoftTimeLimitExceeded, which run_generation records as a failed job.
    soft_time_limit=settings.SYNTHETIC_GENERATION_TIMEOUT_SECONDS + 30,
)
def run_synthetic_generation_job(self, generation_id: str) -> str:  # noqa: ANN001
    """Process a synthetic dataset generation. ``generation_id`` is a UUID string."""
    logger.info("Worker picked up synthetic generation %s", generation_id)
    asyncio.run(_run_synthetic(uuid.UUID(generation_id)))
    return generation_id


@celery_app.task(name="evalforge.cleanup_expired_reports", bind=True, max_retries=0)
def cleanup_expired_reports_job(self) -> int:  # noqa: ANN001 - Celery self
    """Delete expired report artifacts (rows + files) across all orgs.

    Driven on a schedule by Celery beat (see ``celery_app.beat_schedule``) and
    safe to run manually. Returns the number of reports deleted.
    """
    deleted = asyncio.run(_cleanup_reports())
    if deleted:
        logger.info("Scheduled cleanup removed %d expired report(s)", deleted)
    return deleted


def enqueue_eval_run(run_id: uuid.UUID) -> str:
    """Enqueue an eval run and return the Celery task id.

    Isolated here so the API can schedule work without importing Celery
    internals, and so tests can patch a single function.
    """
    async_result = run_eval_job.delay(str(run_id))
    return async_result.id


def enqueue_redteam_run(redteam_run_id: uuid.UUID) -> str:
    """Enqueue a red-team run and return the Celery task id."""
    async_result = run_redteam_job.delay(str(redteam_run_id))
    return async_result.id


def enqueue_synthetic_generation(generation_id: uuid.UUID) -> str:
    """Enqueue a synthetic generation job and return the Celery task id."""
    async_result = run_synthetic_generation_job.delay(str(generation_id))
    return async_result.id
