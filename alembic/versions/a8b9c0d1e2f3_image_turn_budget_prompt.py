"""Update image_gen preset with the per-turn image budget instructions.

Revision ID: a8b9c0d1e2f3
Revises: f7b8c9d0e1f2
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a8b9c0d1e2f3"
down_revision: str | Sequence[str] | None = "f7b8c9d0e1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    from app.db.seed import IMAGE_GEN_PROMPT

    op.execute(
        sa.text(
            "UPDATE presets SET system_prompt = :prompt WHERE slug = 'image_gen'"
        ).bindparams(prompt=IMAGE_GEN_PROMPT)
    )


def downgrade() -> None:
    pass
