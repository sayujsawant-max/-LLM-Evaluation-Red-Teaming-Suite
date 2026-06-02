"""JSON report renderer — pretty, safely serialized JSON."""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any


def _default(value: Any) -> Any:
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, set):
        return sorted(value)
    return str(value)


def render(report_data: dict[str, Any]) -> bytes:
    """Serialize the report data dict to pretty JSON bytes."""
    text = json.dumps(report_data, indent=2, ensure_ascii=False, default=_default)
    return text.encode("utf-8")
