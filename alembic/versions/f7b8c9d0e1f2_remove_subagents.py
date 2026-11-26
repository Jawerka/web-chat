"""Archive subagent run history and remove per-conversation switch."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f7b8c9d0e1f2"
down_revision: str | Sequence[str] | None = ("d4e5f6a7b8c9", "f6a7b8c9d0e1")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.rename_table("subagent_runs", "subagent_runs_archive")
    op.drop_column("conversations", "subagents_enabled")


def downgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column("subagents_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.rename_table("subagent_runs_archive", "subagent_runs")
