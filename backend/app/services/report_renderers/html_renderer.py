"""HTML report renderer — a standalone, professional report page.

Self-contained: inline CSS, no external assets, no scripts. All dynamic values
are HTML-escaped, so model output / user text can never inject markup.
"""

from __future__ import annotations

from html import escape
from typing import Any

_CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; background: #f5f6f8; color: #1a1d21;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica,
  Arial, sans-serif; line-height: 1.5; }
.wrap { max-width: 920px; margin: 0 auto; padding: 32px 20px 64px; }
header.report { border-bottom: 2px solid #e3e6ea; padding-bottom: 16px;
  margin-bottom: 24px; }
.eyebrow { text-transform: uppercase; letter-spacing: .08em; font-size: 12px;
  font-weight: 600; color: #6b7280; }
h1 { font-size: 26px; margin: 4px 0 6px; }
.gen { font-size: 13px; color: #6b7280; }
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px,1fr));
  gap: 12px; margin: 20px 0 8px; }
.card { background: #fff; border: 1px solid #e3e6ea; border-radius: 10px;
  padding: 14px 16px; }
.card .label { font-size: 12px; color: #6b7280; }
.card .value { font-size: 20px; font-weight: 600; margin-top: 4px; }
section.block { margin-top: 28px; }
section.block h2 { font-size: 16px; margin: 0 0 10px; }
table { width: 100%; border-collapse: collapse; background: #fff;
  border: 1px solid #e3e6ea; border-radius: 10px; overflow: hidden; font-size: 14px; }
th, td { text-align: left; padding: 8px 12px; border-bottom: 1px solid #eef0f3;
  vertical-align: top; }
th { background: #fafbfc; font-size: 12px; color: #6b7280; font-weight: 600; }
tr:last-child td { border-bottom: none; }
.kv td:first-child { color: #6b7280; width: 220px; }
.text { background: #fff; border: 1px solid #e3e6ea; border-radius: 10px;
  padding: 14px 16px; font-size: 14px; }
footer.report { margin-top: 40px; padding-top: 16px; border-top: 1px solid #e3e6ea;
  font-size: 12px; color: #9aa1ab; }
"""


def _summary_cards(summary: dict[str, Any]) -> str:
    if not summary:
        return ""
    cards = "".join(
        f'<div class="card"><div class="label">{escape(str(k))}</div>'
        f'<div class="value">{escape("—" if v is None else str(v))}</div></div>'
        for k, v in summary.items()
    )
    return f'<div class="cards">{cards}</div>'


def _meta_table(meta: list[Any]) -> str:
    if not meta:
        return ""
    rows = "".join(
        f"<tr><td>{escape(str(k))}</td><td>{escape(str(v))}</td></tr>" for k, v in meta
    )
    return f'<table class="kv"><tbody>{rows}</tbody></table>'


def _render_section(section: dict[str, Any]) -> str:
    heading = escape(str(section.get("heading", "")))
    kind = section.get("kind")
    body = ""
    if kind == "metrics":
        items = section.get("items") or []
        cards = "".join(
            f'<div class="card"><div class="label">'
            f'{escape(str(it.get("label", "")))}</div>'
            f'<div class="value">{escape(str(it.get("value", "")))}</div></div>'
            for it in items
        )
        body = f'<div class="cards">{cards}</div>'
    elif kind == "table":
        columns = section.get("columns") or []
        head = "".join(f"<th>{escape(str(c))}</th>" for c in columns)
        rows_html = ""
        for row in section.get("rows") or []:
            cells = "".join(
                f"<td>{escape('' if c is None else str(c))}</td>" for c in row
            )
            rows_html += f"<tr>{cells}</tr>"
        body = (
            f"<table><thead><tr>{head}</tr></thead>" f"<tbody>{rows_html}</tbody></table>"
        )
    elif kind == "keyvalue":
        rows = "".join(
            f"<tr><td>{escape(str(k))}</td><td>{escape(str(v))}</td></tr>"
            for k, v in (section.get("items") or [])
        )
        body = f'<table class="kv"><tbody>{rows}</tbody></table>'
    elif kind == "text":
        body = f'<div class="text">{escape(str(section.get("text", "")))}</div>'
    return f'<section class="block"><h2>{heading}</h2>{body}</section>'


def render(report_data: dict[str, Any]) -> bytes:
    title = escape(str(report_data.get("title", "Report")))
    report_type = escape(str(report_data.get("report_type", "")))
    generated_at = escape(str(report_data.get("generated_at", "")))
    description = report_data.get("description")

    parts = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{title}</title>",
        f"<style>{_CSS}</style>",
        "</head><body><div class='wrap'>",
        "<header class='report'>",
        f'<div class="eyebrow">EvalForge AI · {report_type}</div>',
        f"<h1>{title}</h1>",
    ]
    if description:
        parts.append(f"<p class='gen'>{escape(str(description))}</p>")
    parts.append(f"<p class='gen'>Generated {generated_at}</p>")
    parts.append("</header>")

    parts.append(_summary_cards(report_data.get("summary") or {}))

    meta = report_data.get("meta") or []
    if meta:
        parts.append("<section class='block'><h2>Details</h2>")
        parts.append(_meta_table(meta))
        parts.append("</section>")

    for section in report_data.get("sections") or []:
        parts.append(_render_section(section))

    parts.append(
        "<footer class='report'>Generated by EvalForge AI — "
        "LLM Evaluation &amp; Red-Teaming Suite.</footer>"
    )
    parts.append("</div></body></html>")
    return "".join(parts).encode("utf-8")
