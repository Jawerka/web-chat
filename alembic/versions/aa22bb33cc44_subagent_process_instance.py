"""Add process identity to subagent runs for restart recovery."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "aa22bb33cc44"
down_revision: str | Sequence[str] | None = "b0c1d2e3f4a5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "subagent_runs",
        sa.Column("process_instance_id", sa.Uuid(), nullable=True),
    )
    op.create_index(
        "ix_subagent_runs_process_instance_id",
        "subagent_runs",
        ["process_instance_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_subagent_runs_process_instance_id", table_name="subagent_runs")
    op.drop_column("subagent_runs", "process_instance_id")
