"""Persistence models.

Foundation records are the non-secret settings table and a smoke record used to
prove data survives a restart. The Milestone 1 vertical slice adds the mutable
interview session (spec §9), its canonical graph draft, Phase 1 clarification
history, Deep Dive probes and conversation turns, per-rule validation counters,
and a small idempotency record used by create/save/clarification/Deep Dive
retries (spec §5.2, §5.6, §8.4, §10.10). It also adds immutable interview
revisions with their dual hashes and the evaluations bound to them (spec §5.4,
§9).
"""

from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

#: Prefix for the durable pre-parse normalization counters kept in
#: ``validation_rule_counts`` alongside the tier-1/tier-2 rejection counters
#: (spec §10.1, §10.10). Counts only; no content is ever written.
NORMALIZATION_COUNTER_PREFIX = "normalization."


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
    #: Session-level Deep Dive outcome (spec §5.6): one of ``not_started``,
    #: ``active``, ``completed``, or ``finished_early``. Provider-operation
    #: pending/failed state never lives here.
    deep_dive_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="not_started"
    )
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


class ClarificationRecord(Base):
    """One candidate clarification question and its grounded answer.

    The sequence is stable within a session and constrained unique so a
    concurrent retry cannot assign two answers the same order (spec §8.4).
    ``supporting_fact_ids`` and ``fallback_rule_ids`` are JSON arrays of
    identifiers only; no prompt, key, or raw provider payload is stored.
    """

    __tablename__ = "clarification_records"
    __table_args__ = (
        UniqueConstraint(
            "session_id", "sequence", name="uq_clarification_session_sequence"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_fact_ids_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="[]"
    )
    grounded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fallback_rule_ids_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="[]"
    )
    provider: Mapped[str] = mapped_column(String(128), nullable=False)
    model: Mapped[str] = mapped_column(String(256), nullable=False)
    capability_tier: Mapped[str] = mapped_column(String(8), nullable=False)
    prompt_template_version: Mapped[str] = mapped_column(String(32), nullable=False)
    normalization_applied: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    repair_attempted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class ValidationRuleCount(Base):
    """A count of tier-1/tier-2 rule violations, keyed by stable rule ID.

    Only counts are stored. The rule message, candidate text, prompt, and
    provider payload are never written here (spec §10.10).
    """

    __tablename__ = "validation_rule_counts"

    rule_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


def normalization_counter_key(operation: str) -> str:
    """The durable counter key for one gateway operation's normalization use."""

    return f"{NORMALIZATION_COUNTER_PREFIX}{operation}"


def is_normalization_counter(key: str) -> bool:
    return key.startswith(NORMALIZATION_COUNTER_PREFIX)


def normalization_operation(key: str) -> str:
    return key[len(NORMALIZATION_COUNTER_PREFIX) :]


async def increment_counter(db: AsyncSession, key: str) -> None:
    """Increment one count-only counter by one, creating it if needed.

    The key is a stable rule ID or a ``normalization.<operation>`` key. No
    message, prompt, candidate text, provider payload, or credential is ever
    stored (spec §10.10).
    """

    statement = (
        sqlite_insert(ValidationRuleCount)
        .values(rule_id=key, count=1, updated_at=utcnow())
        .on_conflict_do_update(
            index_elements=[ValidationRuleCount.rule_id],
            set_={
                "count": ValidationRuleCount.count + 1,
                "updated_at": utcnow(),
            },
        )
    )
    await db.execute(statement)


class DeepDiveProbeRecord(Base):
    """One persisted primary probe (spec §5.6, §9, §10.4).

    The frozen ``DeepDiveProbe`` contract owns the persisted shape; this table
    stores its canonical JSON columns. ``context_snapshot_json`` keeps the
    projection the probe was generated from so the question stays understandable
    after the candidate edits or deletes a referenced node. ``rationale`` is
    internal selection metadata and is never returned by the candidate-facing API.
    """

    __tablename__ = "deep_dive_probes"
    __table_args__ = (
        UniqueConstraint(
            "session_id", "probe_order", name="uq_deep_dive_probe_session_order"
        ),
    )

    probe_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    probe_order: Mapped[int] = mapped_column(Integer, nullable=False)
    concern_id: Mapped[str] = mapped_column(String(128), nullable=False)
    topic: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    references_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    stress_scenario_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    context_snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    versions_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    follow_up_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class DeepDiveTurnRecord(Base):
    """One persisted interviewer or candidate Deep Dive turn (spec §9, §10.5).

    The per-probe sequence is unique so a retry cannot create a duplicate
    interviewer or candidate message (spec §8.4). Interviewer turns retain
    provider/model/prompt metadata; candidate turns carry no provider metadata.
    """

    __tablename__ = "deep_dive_turns"
    __table_args__ = (
        UniqueConstraint(
            "probe_id", "sequence", name="uq_deep_dive_turn_probe_sequence"
        ),
    )

    turn_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    probe_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("deep_dive_probes.probe_id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    operation: Mapped[str] = mapped_column(String(32), nullable=False)
    artifact_refs_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    provider: Mapped[str | None] = mapped_column(String(128), nullable=True)
    model: Mapped[str | None] = mapped_column(String(256), nullable=True)
    prompt_template_version: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )



class InterviewRevision(Base):
    """One immutable submitted revision (spec §9).

    The snapshot payload, both SHA-256 hashes, the five hash-input version
    references, and the projection/normalization versions are stored once and
    never mutated. ``(session_id, revision_number)`` is unique so a retry cannot
    create two revisions with the same monotonic number.
    """

    __tablename__ = "interview_revisions"
    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "revision_number",
            name="uq_interview_revision_session_number",
        ),
    )

    revision_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    semantic_content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    versions_json: Mapped[str] = mapped_column(Text, nullable=False)
    graph_context_projection_schema_version: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    design_context_projection_schema_version: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    excerpt_normalization_version: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    design_context_fingerprint: Mapped[str] = mapped_column(
        String(64), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class EvaluationRecord(Base):
    """One evaluation bound to exactly one immutable revision (spec §9).

    A revision may be evaluated more than once if a retry or re-evaluation is
    explicitly requested; completed evaluations are never overwritten. The
    result payload carries the criteria and the backend-merged static findings.
    ``status`` is one of ``pending``, ``running``, ``completed``, ``failed`` or
    ``interrupted``. Startup recovery moves a stale ``running`` row to
    ``interrupted`` so a retry can run against the same revision.
    """

    __tablename__ = "evaluations"

    evaluation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    revision_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("interview_revisions.revision_id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(String(128), nullable=False)
    model: Mapped[str] = mapped_column(String(256), nullable=False)
    capability_tier: Mapped[str] = mapped_column(String(32), nullable=False)
    calibration_status: Mapped[str] = mapped_column(String(16), nullable=False)
    evaluator_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    evaluator_label: Mapped[str] = mapped_column(String(128), nullable=False)
    is_mock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    semantic_content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    rubric_id: Mapped[str] = mapped_column(String(128), nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(128), nullable=False)
    judge_prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    evaluation_schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    graph_schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    graph_context_projection_schema_version: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    design_context_projection_schema_version: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    excerpt_normalization_version: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    design_context_fingerprint: Mapped[str] = mapped_column(
        String(64), nullable=False
    )
    check_kind_set_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
