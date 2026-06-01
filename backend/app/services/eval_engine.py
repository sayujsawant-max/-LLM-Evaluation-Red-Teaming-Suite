"""Evaluation engine orchestrator (stub).

Phase 4-6 implement the async, batched metric pipeline: load a dataset, call the
provider via :class:`~app.services.llm_client.LLMClient`, score each row through
a metric pipeline (rule-based + LLM-as-judge), and persist results. Phase 1
ships the interface only.
"""

from __future__ import annotations

import uuid


class EvalEngine:
    """Orchestrates a single eval run end-to-end.

    Not implemented in Phase 1.
    """

    async def run_job(self, run_id: uuid.UUID) -> None:
        raise NotImplementedError(
            "EvalEngine.run_job is implemented in Phase 4 (Celery + metric pipeline)."
        )
