"""Add metadata and lineage for subagent tree controls."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: str | Sequence[str] | None = "bb33cc44dd55"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("subagent_runs", sa.Column("model_name", sa.String(length=200), nullable=True))
    op.add_column("subagent_runs", sa.Column("retry_of_run_id", sa.Uuid(), nullable=True))
    op.add_column("subagent_runs", sa.Column("retry_input_json", sa.JSON(), nullable=True))
    op.create_foreign_key(
        "fk_subagent_runs_retry_of_run_id",
        "subagent_runs",
        "subagent_runs",
        ["retry_of_run_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "uq_subagent_runs_retry_of_run_id",
        "subagent_runs",
        ["retry_of_run_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_subagent_runs_retry_of_run_id", table_name="subagent_runs")
    op.drop_constraint("fk_subagent_runs_retry_of_run_id", "subagent_runs", type_="foreignkey")
    op.drop_column("subagent_runs", "retry_input_json")
    op.drop_column("subagent_runs", "retry_of_run_id")
    op.drop_column("subagent_runs", "model_name")
