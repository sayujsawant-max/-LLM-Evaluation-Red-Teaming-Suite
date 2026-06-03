"""Celery application for asynchronous eval/red-team jobs.

Redis is both the broker and the result backend. Tasks live in
``app.workers.eval_tasks`` (declared via ``include`` so the worker registers
them without import cycles).

Run a worker locally with::

    celery -A app.workers.celery_app worker --loglevel=info

In automated tests we never start a real worker — the eval engine is invoked
directly with a test DB session, and the API's enqueue helper is mocked.
"""

from __future__ import annotations

from celery import Celery

from app.config import settings

celery_app = Celery(
    "evalforge",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.workers.eval_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    task_acks_late=True,
    worker_max_tasks_per_child=100,
    timezone="UTC",
    # On Windows the prefork pool is unstable; solo keeps local dev simple.
    # (Production runs on Linux where prefork is the default.)
)

# Periodic maintenance: sweep expired report artifacts. Runs only when a beat
# scheduler is started (`celery -A app.workers.celery_app beat`); set
# REPORT_CLEANUP_INTERVAL_SECONDS=0 to disable.
if settings.REPORT_CLEANUP_INTERVAL_SECONDS > 0:
    celery_app.conf.beat_schedule = {
        "cleanup-expired-reports": {
            "task": "evalforge.cleanup_expired_reports",
            "schedule": float(settings.REPORT_CLEANUP_INTERVAL_SECONDS),
        }
    }
