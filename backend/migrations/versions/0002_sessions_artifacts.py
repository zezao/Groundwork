"""Milestone 1: interview sessions and idempotency records.

Revision ID: 0002_sessions_artifacts
Revises: 0001_foundation_baseline
Create Date: 2026-12-06

The session row pins the problem, knowledge-profile, rubric, and interviewer
profile versions at creation (spec §14.2). Candidate Phase 1-2 artifacts are
stored as canonical JSON owned by the frozen artifact contracts. The
idempotency table makes create/save retries safe (spec §5.2, §8.4).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_sessions_artifacts"
down_revision: str | None = "0001_foundation_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "interview_sessions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("problem_id", sa.String(length=128), nullable=False),
        sa.Column("problem_version", sa.String(length=128), nullable=False),
        sa.Column("knowledge_profile_id", sa.String(length=128), nullable=False),
        sa.Column("knowledge_profile_version", sa.String(length=128), nullable=False),
        sa.Column("rubric_id", sa.String(length=128), nullable=False),
        sa.Column("rubric_version", sa.String(length=128), nullable=False),
        sa.Column("interviewer_profile_id", sa.String(length=128), nullable=False),
        sa.Column("interviewer_profile_version", sa.String(length=128), nullable=False),
        sa.Column("current_phase", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("artifacts_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "idempotency_records",
        sa.Column("key", sa.String(length=255), nullable=False),
        sa.Column("operation", sa.String(length=64), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("response_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("idempotency_records")
    op.drop_table("interview_sessions")
