"""Milestone 1: canonical graph document and layout columns on sessions.

Revision ID: 0003_session_graph
Revises: 0002_sessions_artifacts
Create Date: 2026-12-06

The canonical ``GraphDocument`` and the presentation-only ``GraphLayout`` are
stored separately (spec §8.3). Both are canonical JSON owned by the frozen graph
contracts; no React Flow objects are persisted. Existing sessions start with an
empty draft so their Phase 3 gate reports incompleteness rather than an error.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_session_graph"
down_revision: str | None = "0002_sessions_artifacts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "interview_sessions",
        sa.Column(
            "graph_document_json",
            sa.Text(),
            nullable=False,
            server_default='{"schema_version":1,"nodes":[],"edges":[]}',
        ),
    )
    op.add_column(
        "interview_sessions",
        sa.Column(
            "graph_layout_json",
            sa.Text(),
            nullable=False,
            server_default='{"schema_version":1,"positions":{}}',
        ),
    )


def downgrade() -> None:
    with op.batch_alter_table("interview_sessions") as batch:
        batch.drop_column("graph_layout_json")
        batch.drop_column("graph_document_json")
