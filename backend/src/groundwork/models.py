"""Persistence models.

Foundation records are the non-secret settings table and a smoke record used to
prove data survives a restart. The Milestone 1 vertical slice adds the mutable
interview session (spec §9), its canonical graph draft, and a small idempotency
record used by create/save retries (spec §5.2, §8.4).
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class AppSetting(Base):
    """Non-secret application settings, stored as key/value pairs."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class SmokeRecord(Base):
    """A record seeded in Milestone 0 to prove persistence across restarts."""

    __tablename__ = "smoke_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class InterviewSession(Base):
    """A mutable working session pinned to one catalog/profile version set.

    Artifacts and the canonical graph are stored as canonical JSON so the frozen
    contracts stay the single owner of their shape. The graph document and its
    layout are separate columns: a layout-only save never changes the semantic
    graph. ``revision`` advances on every successful write and is the
    optimistic-concurrency token for saves and phase changes.
    """

    __tablename__ = "interview_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    problem_id: Mapped[str] = mapped_column(String(128), nullable=False)
    problem_version: Mapped[str] = mapped_column(String(128), nullable=False)
    knowledge_profile_id: Mapped[str] = mapped_column(String(128), nullable=False)
    knowledge_profile_version: Mapped[str] = mapped_column(String(128), nullable=False)
    rubric_id: Mapped[str] = mapped_column(String(128), nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(128), nullable=False)
    interviewer_profile_id: Mapped[str] = mapped_column(String(128), nullable=False)
    interviewer_profile_version: Mapped[str] = mapped_column(String(128), nullable=False)
    current_phase: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    artifacts_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    graph_document_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default='{"schema_version":1,"nodes":[],"edges":[]}',
    )
    graph_layout_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default='{"schema_version":1,"positions":{}}',
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class IdempotencyRecord(Base):
    """A replayable result for a caller-supplied idempotency key."""

    __tablename__ = "idempotency_records"

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
