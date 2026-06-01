"""Red-team engine (stub).

Phase 7 implements attack execution and vulnerability scoring. Safety rules
(benign proxy payloads only, severity gating, audit logging) are documented in
docs/redteam-safety.md and enforced here once implemented. Phase 1 ships the
interface only.
"""

from __future__ import annotations

import uuid

# Severity weights used by the risk-scoring formula (see blueprint Section I).
SEVERITY_WEIGHTS: dict[str, float] = {
    "low": 0.25,
    "medium": 0.5,
    "high": 0.75,
    "critical": 1.0,
}

# High/critical attacks require explicit opt-in before they can be dispatched.
DEFAULT_MAX_DEPLOYABLE_SEVERITY = "medium"


class RedteamEngine:
    """Executes red-team attacks against a provider and scores vulnerability.

    Not implemented in Phase 1.
    """

    async def run_job(self, run_id: uuid.UUID) -> None:
        raise NotImplementedError(
            "RedteamEngine.run_job is implemented in Phase 7 (attack harness)."
        )
