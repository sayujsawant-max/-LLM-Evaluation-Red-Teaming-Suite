"""PDF report renderer (ReportLab).

Kept behind a clean interface: if ReportLab is not installed, ``render`` raises
:class:`ReportRenderUnavailable` so the report service can skip PDF and still
produce HTML/JSON/CSV. Layout is intentionally simple (title, summary, key
metrics, sections, tables).
"""

from __future__ import annotations

from typing import Any

from app.services.report_renderers.base import ReportRenderUnavailable


def _require_reportlab():  # noqa: ANN202 - returns a bag of reportlab symbols
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            Paragraph as P,
        )
        from reportlab.platypus import (
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except ImportError as exc:  # pragma: no cover - exercised via monkeypatch
        raise ReportRenderUnavailable(
            "PDF rendering requires the 'reportlab' package. Install it "
            "(pip install reportlab) or use the html/json/csv formats."
        ) from exc
    return {
        "colors": colors,
        "A4": A4,
        "styles": getSampleStyleSheet(),
        "mm": mm,
        "SimpleDocTemplate": SimpleDocTemplate,
        "Spacer": Spacer,
        "Table": Table,
        "TableStyle": TableStyle,
        "P": P,
    }


def render(report_data: dict[str, Any]) -> bytes:
    """Render the report data to PDF bytes (raises ReportRenderUnavailable)."""
    import io

    rl = _require_reportlab()
    styles = rl["styles"]
    P = rl["P"]
    Spacer = rl["Spacer"]
    Table = rl["Table"]
    TableStyle = rl["TableStyle"]
    colors = rl["colors"]
    mm = rl["mm"]

    buffer = io.BytesIO()
    doc = rl["SimpleDocTemplate"](
        buffer,
        pagesize=rl["A4"],
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=str(report_data.get("title", "Report")),
    )

    story: list[Any] = []
    story.append(P(_esc(report_data.get("title", "Report")), styles["Title"]))
    story.append(
        P(
            f"EvalForge AI · {_esc(report_data.get('report_type', ''))} · "
            f"generated {_esc(report_data.get('generated_at', ''))}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 8))

    def _table(columns: list[Any], rows: list[list[Any]]) -> Any:
        data = [[P(_esc(c), styles["Normal"]) for c in columns]] + [
            [P(_esc(cell), styles["Normal"]) for cell in row] for row in rows
        ]
        tbl = Table(data, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f0f2f5")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#374151")),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#dfe3e8")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#fafbfc")],
                    ),
                ]
            )
        )
        return tbl

    # Summary as a 2-column table.
    summary = report_data.get("summary") or {}
    if summary:
        story.append(P("Summary", styles["Heading2"]))
        story.append(
            _table(["Metric", "Value"], [[k, _v(v)] for k, v in summary.items()])
        )
        story.append(Spacer(1, 10))

    meta = report_data.get("meta") or []
    if meta:
        story.append(P("Details", styles["Heading2"]))
        story.append(_table(["Field", "Value"], [[k, _v(v)] for k, v in meta]))
        story.append(Spacer(1, 10))

    for section in report_data.get("sections") or []:
        heading = section.get("heading", "")
        kind = section.get("kind")
        story.append(P(_esc(heading), styles["Heading2"]))
        if kind == "metrics":
            items = section.get("items") or []
            story.append(
                _table(
                    ["Metric", "Value"],
                    [[it.get("label", ""), _v(it.get("value"))] for it in items],
                )
            )
        elif kind == "table":
            story.append(_table(section.get("columns") or [], section.get("rows") or []))
        elif kind == "keyvalue":
            story.append(
                _table(
                    ["Field", "Value"],
                    [[k, _v(v)] for k, v in section.get("items") or []],
                )
            )
        elif kind == "text":
            story.append(P(_esc(section.get("text", "")), styles["Normal"]))
        story.append(Spacer(1, 10))

    doc.build(story)
    return buffer.getvalue()


def _esc(value: Any) -> str:
    from html import escape

    return escape("" if value is None else str(value))


def _v(value: Any) -> str:
    return _esc("—" if value is None else value)
