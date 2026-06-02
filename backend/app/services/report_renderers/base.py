"""Shared types for report renderers (Phase 11)."""

from __future__ import annotations


class ReportRenderUnavailable(Exception):
    """Raised when a renderer's engine (e.g. the PDF engine) is unavailable."""


# Format -> HTTP content type for downloads.
CONTENT_TYPES: dict[str, str] = {
    "json": "application/json",
    "csv": "text/csv",
    "html": "text/html",
    "pdf": "application/pdf",
    "markdown": "text/markdown",
}

# Format -> file extension.
EXTENSIONS: dict[str, str] = {
    "json": "json",
    "csv": "csv",
    "html": "html",
    "pdf": "pdf",
    "markdown": "md",
}
