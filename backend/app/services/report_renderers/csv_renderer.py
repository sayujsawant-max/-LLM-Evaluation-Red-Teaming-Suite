"""CSV report renderer — one row per result/provider/violation.

Uses the ``csv`` block of the report data (``{"columns": [...], "rows": [...]}``).
Always returns a valid CSV with a header row, even when there are no data rows.
Dict/list cell values are JSON-encoded so the CSV stays single-valued per cell.
"""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, dict | list):
        return json.dumps(value, ensure_ascii=False, default=str)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Decimal):
        return str(float(value))
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def render(report_data: dict[str, Any]) -> bytes:
    """Render the report's tabular ``csv`` block to CSV bytes."""
    block = report_data.get("csv") or {}
    columns: list[str] = block.get("columns") or []
    rows: list[dict[str, Any]] = block.get("rows") or []

    if not columns and rows:
        # Derive columns from the first row if none were declared.
        columns = list(rows[0].keys())

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([_cell(row.get(col)) for col in columns])
    return buffer.getvalue().encode("utf-8")
