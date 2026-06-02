"""Report renderers (Phase 11).

Each renderer exposes ``render(report_data) -> bytes``. The ``RENDERERS`` registry
maps a format string to its renderer; :data:`CONTENT_TYPES` / :data:`EXTENSIONS`
live in ``base``. PDF rendering may raise :class:`ReportRenderUnavailable`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.services.report_renderers import (
    csv_renderer,
    html_renderer,
    json_renderer,
    markdown_renderer,
    pdf_renderer,
)
from app.services.report_renderers.base import (
    CONTENT_TYPES,
    EXTENSIONS,
    ReportRenderUnavailable,
)

RENDERERS: dict[str, Callable[[dict[str, Any]], bytes]] = {
    "json": json_renderer.render,
    "csv": csv_renderer.render,
    "html": html_renderer.render,
    "pdf": pdf_renderer.render,
    "markdown": markdown_renderer.render,
}

__all__ = [
    "RENDERERS",
    "CONTENT_TYPES",
    "EXTENSIONS",
    "ReportRenderUnavailable",
    "json_renderer",
    "csv_renderer",
    "html_renderer",
    "pdf_renderer",
    "markdown_renderer",
]
