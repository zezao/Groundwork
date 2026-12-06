"""Milestone 1: immutable interview revisions and mocked evaluations.

Revision ID: 0006_revisions_evaluations
Revises: 0005_deep_dives
Create Date: 2026-12-06

A revision row stores the canonical ``RevisionSnapshot`` payload, both SHA-256
hashes, the five hash-input version references, and the projection/normalization
versions used to serialize it. Rows are inserted once and never updated.

An evaluation row references exactly one revision, records the evaluator's
provider/model/capability tier and ``calibration_status`` plus the projection,
rubric, judge-prompt, evaluation-schema, and excerpt-normalization versions, and
holds the structured result (criteria and backend-merged static findings). A
mock evaluation sets ``is_mock`` and an explicit label; it never stores
``verified`` (spec §9, §10.7-§10.8, §10.11).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_revisions_evaluations"
down_revision: str | None = "0005_deep_dives"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "interview_revisions",
        sa.Column("revision_id", sa.String(length=64), nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("snapshot_json", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("semantic_content_hash", sa.String(length=64), nullable=False),
        sa.Column("versions_json", sa.Text(), nullable=False),
        sa.Column(
            "graph_context_projection_schema_version",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "design_context_projection_schema_version",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column("excerpt_normalization_version", sa.Integer(), nullable=False),
        sa.Column("design_context_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"], ["interview_sessions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("revision_id"),
        sa.UniqueConstraint(
            "session_id",
            "revision_number",
            name="uq_interview_revision_session_number",
        ),
    )
    op.create_table(
        "evaluations",
        sa.Column("evaluation_id", sa.String(length=64), nullable=False),
        sa.Column("revision_id", sa.String(length=64), nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=128), nullable=False),
        sa.Column("model", sa.String(length=256), nullable=False),
        sa.Column("capability_tier", sa.String(length=32), nullable=False),
        sa.Column("calibration_status", sa.String(length=16), nullable=False),
        sa.Column("evaluator_kind", sa.String(length=16), nullable=False),
        sa.Column("evaluator_label", sa.String(length=128), nullable=False),
        sa.Column("is_mock", sa.Boolean(), nullable=False),
        sa.Column("semantic_content_hash", sa.String(length=64), nullable=False),
        sa.Column("rubric_id", sa.String(length=128), nullable=False),
        sa.Column("rubric_version", sa.String(length=128), nullable=False),
        sa.Column("judge_prompt_version", sa.String(length=64), nullable=False),
        sa.Column("evaluation_schema_version", sa.Integer(), nullable=False),
        sa.Column("graph_schema_version", sa.Integer(), nullable=False),
        sa.Column(
            "graph_context_projection_schema_version",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "design_context_projection_schema_version",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column("excerpt_normalization_version", sa.Integer(), nullable=False),
        sa.Column("design_context_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("check_kind_set_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("error_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["revision_id"],
            ["interview_revisions.revision_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"], ["interview_sessions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("evaluation_id"),
    )


def downgrade() -> None:
    op.drop_table("evaluations")
    op.drop_table("interview_revisions")
