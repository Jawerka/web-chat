"""Turn draft idempotency and attachment ownership."""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "bb33cc44dd55"
down_revision: str | Sequence[str] | None = "aa22bb33cc44"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("messages", sa.Column("client_message_id", sa.Uuid(), nullable=True))
    op.create_index(
        "uq_messages_conversation_client_id",
        "messages",
        ["conversation_id", "client_message_id"],
        unique=True,
    )
    op.add_column("attachments", sa.Column("draft_id", sa.String(length=64), nullable=True))
    op.create_index("ix_attachments_draft_id", "attachments", ["draft_id"], unique=False)

def downgrade() -> None:
    op.drop_index("ix_attachments_draft_id", table_name="attachments")
    op.drop_column("attachments", "draft_id")
    op.drop_index("uq_messages_conversation_client_id", table_name="messages")
    op.drop_column("messages", "client_message_id")
