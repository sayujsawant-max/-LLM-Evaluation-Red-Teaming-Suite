"""Robust parsing of judge JSON output.

Judge models sometimes wrap JSON in markdown fences or add stray prose. This
parser recovers the JSON object best-effort and never raises — callers treat a
``None`` result as a judge failure.
"""

from __future__ import annotations

import json
import re
from typing import Any

_FENCE_OPEN = re.compile(r"^```[a-zA-Z0-9]*\s*")
_FENCE_CLOSE = re.compile(r"\s*```$")


def _try_load(text: str) -> dict[str, Any] | None:
    try:
        value = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def parse_judge_json(raw_text: str | None) -> dict[str, Any] | None:
    """Parse a JSON object out of ``raw_text``; return ``None`` on failure."""
    if not raw_text or not raw_text.strip():
        return None

    text = raw_text.strip()

    # Strip a surrounding markdown code fence, if present.
    if text.startswith("```"):
        text = _FENCE_OPEN.sub("", text)
        text = _FENCE_CLOSE.sub("", text).strip()

    # 1) Direct parse.
    direct = _try_load(text)
    if direct is not None:
        return direct

    # 2) Substring between the first '{' and the last '}'.
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        bracketed = _try_load(text[start : end + 1])
        if bracketed is not None:
            return bracketed

    return None
