"""image_gen preset prompt: omit recipe for Forge Neo

Revision ID: f6a7b8c9d0e1
Revises: a1b2c3d4e5f6
Create Date: 2026-08-14 15:00:00.000000

Data-only: UPDATE presets.system_prompt WHERE slug='image_gen'.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f6a7b8c9d0e1"
down_revision: str | Sequence[str] | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    from app.db.seed import IMAGE_GEN_PROMPT

    dbapi = getattr(op.get_bind().connection, "dbapi_connection", None)
    if dbapi is not None and hasattr(dbapi, "set_client_encoding"):
        dbapi.set_client_encoding("UTF8")
    op.execute(
        sa.text(
            "UPDATE presets SET system_prompt = :prompt WHERE slug = 'image_gen'"
        ).bindparams(prompt=IMAGE_GEN_PROMPT)
    )


def downgrade() -> None:
    pass
