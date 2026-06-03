"""Approximate USD cost estimation for LLM completions.

Prices are expressed in USD **per 1,000 tokens** as ``(input, output)`` tuples.

⚠️ These figures are approximate and were hand-entered for a handful of common
models. They are intended for relative comparison and budgeting in eval runs,
not billing. Update this table as provider pricing changes, and consider pulling
live pricing (e.g. from litellm's cost map) in a later phase.
"""

from __future__ import annotations

# The month these prices were last verified. Surface this in the UI / reports so
# cost figures are read as "approximate, as of <date>" rather than authoritative.
PRICING_AS_OF = "2025-10"

# (input_per_1k, output_per_1k) in USD. Keys are matched against the model name.
# Ordered conceptually most-specific first; matching sorts by key length.
PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.00015, 0.00060),
    "gpt-4o": (0.00250, 0.01000),
    "claude-3-5-sonnet": (0.00300, 0.01500),
    "claude-3-haiku": (0.00025, 0.00125),
    "gemini-1.5-pro": (0.00125, 0.00500),
    "gemini-1.5-flash": (0.000075, 0.00030),
}

# Longest keys first so "gpt-4o-mini" wins over "gpt-4o".
_MATCH_ORDER = sorted(PRICING_PER_1K, key=len, reverse=True)


def _match_pricing(model: str) -> tuple[float, float] | None:
    name = model.lower()
    for key in _MATCH_ORDER:
        if key in name:
            return PRICING_PER_1K[key]
    return None


def estimate_cost_usd(
    provider: str,
    model: str,
    prompt_tokens: int | None,
    completion_tokens: int | None,
) -> float:
    """Estimate the USD cost of a completion.

    Returns ``0.0`` for local providers (Ollama) and for any model not present
    in the pricing table (cost is unknown rather than assumed).
    """
    if provider.lower() == "ollama":
        return 0.0

    pricing = _match_pricing(model)
    if pricing is None:
        return 0.0  # unknown model — pricing not available

    in_rate, out_rate = pricing
    pt = prompt_tokens or 0
    ct = completion_tokens or 0
    cost = (pt / 1000.0) * in_rate + (ct / 1000.0) * out_rate
    return round(cost, 6)
