"""Milestone 1: Phase 1 clarification history and validation rule counters.

Revision ID: 0004_clarifications
Revises: 0003_session_graph
Create Date: 2026-12-06

A clarification row is one candidate question and its grounded answer, ordered
by a per-session sequence with a unique constraint so a retry cannot create a
duplicate order (spec §8.4). The row stores only identifiers (supporting fact
IDs and fallback rule IDs), provider/model/tier metadata, and no prompt or raw
provider payload.

``validation_rule_counts`` stores counts by stable rule ID only. Tier-2
rejections are recorded as counts, never content (spec §10.10).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_clarifications"
down_revision: str | None = "0003_session_graph"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "clarification_records",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("supporting_fact_ids_json", sa.Text(), nullable=False),
        sa.Column("grounded", sa.Boolean(), nullable=False),
        sa.Column("fallback_rule_ids_json", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(length=128), nullable=False),
        sa.Column("model", sa.String(length=256), nullable=False),
        sa.Column("capability_tier", sa.String(length=8), nullable=False),
        sa.Column("prompt_template_version", sa.String(length=32), nullable=False),
        sa.Column("normalization_applied", sa.Boolean(), nullable=False),
        sa.Column("repair_attempted", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"], ["interview_sessions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "session_id", "sequence", name="uq_clarification_session_sequence"
        ),
    )
    op.create_table(
        "validation_rule_counts",
        sa.Column("rule_id", sa.String(length=128), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("rule_id"),
    )


def downgrade() -> None:
    op.drop_table("validation_rule_counts")
    op.drop_table("clarification_records")
