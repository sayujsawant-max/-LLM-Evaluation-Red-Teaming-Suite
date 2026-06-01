"""Declarative base and shared column mixins for all ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for every EvalForge model."""


class UUIDMixin:
    """Adds a UUID primary key.

    Uses SQLAlchemy's dialect-agnostic ``Uuid`` type (native ``uuid`` on
    PostgreSQL, ``CHAR(32)`` elsewhere) with a client-side default so the models
    work both against Postgres in production and SQLite in the test suite. The
    Postgres migration additionally sets a ``gen_random_uuid()`` server default.
    """

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )


class TimestampMixin:
    """Adds a ``created_at`` timestamp (UTC, set by the database)."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
