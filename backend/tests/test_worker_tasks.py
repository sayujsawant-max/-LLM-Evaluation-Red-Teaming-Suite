"""Exercises the Celery task wiring.

The rest of the suite monkeypatches ``enqueue_*`` so no broker is needed, which
means the task bodies themselves (``.delay()`` dispatch, the ``str -> UUID``
parsing, and the ``asyncio.run`` driver call) are never run. A real Redis broker
is unavailable offline, so we use Celery's *eager* mode to run the genuine task
functions in-process and assert they drive the async engine helpers correctly.
The engine helpers are stubbed (they have their own unit tests); everything from
``enqueue_*`` through the task body is real.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest

from app.workers import eval_tasks
from app.workers.celery_app import celery_app


@pytest.fixture
def eager_celery() -> Iterator[None]:
    prev_eager = celery_app.conf.task_always_eager
    prev_prop = celery_app.conf.task_eager_propagates
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    try:
        yield
    finally:
        celery_app.conf.task_always_eager = prev_eager
        celery_app.conf.task_eager_propagates = prev_prop


def test_tasks_are_registered() -> None:
    for name in (
        "evalforge.run_eval_job",
        "evalforge.run_redteam_job",
        "evalforge.run_synthetic_generation_job",
        "evalforge.cleanup_expired_reports",
    ):
        assert name in celery_app.tasks


def test_cleanup_beat_schedule_registered() -> None:
    schedule = celery_app.conf.beat_schedule
    assert "cleanup-expired-reports" in schedule
    assert (
        schedule["cleanup-expired-reports"]["task"] == "evalforge.cleanup_expired_reports"
    )


def test_cleanup_job_runs_eagerly(
    eager_celery: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_cleanup() -> int:
        return 2

    monkeypatch.setattr(eval_tasks, "_cleanup_reports", fake_cleanup)
    result = eval_tasks.cleanup_expired_reports_job.delay()
    assert result.get() == 2


def test_enqueue_eval_run_drives_engine_eagerly(
    eager_celery: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, uuid.UUID] = {}

    async def fake_run(run_id: uuid.UUID) -> None:
        seen["run_id"] = run_id

    monkeypatch.setattr(eval_tasks, "_run", fake_run)
    run_id = uuid.uuid4()
    task_id = eval_tasks.enqueue_eval_run(run_id)

    assert task_id  # eager dispatch still yields a result id
    assert seen["run_id"] == run_id  # task parsed the UUID and drove the engine


def test_enqueue_redteam_run_drives_engine_eagerly(
    eager_celery: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, uuid.UUID] = {}

    async def fake_run(run_id: uuid.UUID) -> None:
        seen["run_id"] = run_id

    monkeypatch.setattr(eval_tasks, "_run_redteam", fake_run)
    run_id = uuid.uuid4()
    task_id = eval_tasks.enqueue_redteam_run(run_id)

    assert task_id
    assert seen["run_id"] == run_id


def test_enqueue_synthetic_generation_drives_engine_eagerly(
    eager_celery: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, uuid.UUID] = {}

    async def fake_run(generation_id: uuid.UUID) -> None:
        seen["generation_id"] = generation_id

    monkeypatch.setattr(eval_tasks, "_run_synthetic", fake_run)
    generation_id = uuid.uuid4()
    task_id = eval_tasks.enqueue_synthetic_generation(generation_id)

    assert task_id
    assert seen["generation_id"] == generation_id
