"""Milestone 1: Deep Dive probes, conversation turns, and session outcome.

Revision ID: 0005_deep_dives
Revises: 0004_clarifications
Create Date: 2026-12-06

A probe row stores the validated question, its selected concern, the optional
stress scenario, and the ``ProbeContextSnapshot`` it was generated from, so the
question stays understandable after the candidate edits the graph (spec §5.6,
§9). A turn row stores role, per-probe sequence, operation type, and validated
artifact references; interviewer turns also retain provider/model/prompt
metadata, and candidate turns never carry provider data. Neither table stores a
prompt, API key, or raw provider payload.

``interview_sessions.deep_dive_status`` holds the session-level state machine
outcome (``not_started``, ``active``, ``completed``, ``finished_early``).
Provider-operation pending/failed states are deliberately not persisted here
(spec §5.6).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_deep_dives"
down_revision: str | None = "0004_clarifications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "interview_sessions",
        sa.Column(
            "deep_dive_status",
            sa.String(length=16),
            nullable=False,
            server_default="not_started",
        ),
    )
    op.create_table(
        "deep_dive_probes",
        sa.Column("probe_id", sa.String(length=64), nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("probe_order", sa.Integer(), nullable=False),
        sa.Column("concern_id", sa.String(length=128), nullable=False),
        sa.Column("topic", sa.String(length=128), nullable=False),
        sa.Column("category", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("references_json", sa.Text(), nullable=False),
        sa.Column("stress_scenario_id", sa.String(length=128), nullable=True),
        sa.Column("context_snapshot_json", sa.Text(), nullable=False),
        sa.Column("versions_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("follow_up_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"], ["interview_sessions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("probe_id"),
        sa.UniqueConstraint(
            "session_id", "probe_order", name="uq_deep_dive_probe_session_order"
        ),
    )
    op.create_table(
        "deep_dive_turns",
        sa.Column("turn_id", sa.String(length=64), nullable=False),
        sa.Column("probe_id", sa.String(length=64), nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("operation", sa.String(length=32), nullable=False),
        sa.Column("artifact_refs_json", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(length=128), nullable=True),
        sa.Column("model", sa.String(length=256), nullable=True),
        sa.Column("prompt_template_version", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["probe_id"], ["deep_dive_probes.probe_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["session_id"], ["interview_sessions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("turn_id"),
        sa.UniqueConstraint(
            "probe_id", "sequence", name="uq_deep_dive_turn_probe_sequence"
        ),
    )


def downgrade() -> None:
    op.drop_table("deep_dive_turns")
    op.drop_table("deep_dive_probes")
    with op.batch_alter_table("interview_sessions") as batch:
        batch.drop_column("deep_dive_status")
