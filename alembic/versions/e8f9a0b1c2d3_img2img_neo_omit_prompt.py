"""img2img preset prompt: omit recipe for Forge Neo

Revision ID: e8f9a0b1c2d3
Revises: f6a7b8c9d0e1
Create Date: 2026-08-14 15:30:00.000000

Data-only: UPDATE presets.system_prompt WHERE slug='img2img'.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e8f9a0b1c2d3"
down_revision: str | Sequence[str] | None = "f6a7b8c9d0e1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    from app.db.seed import IMG2IMG_PRESET_PROMPT

    dbapi = getattr(op.get_bind().connection, "dbapi_connection", None)
    if dbapi is not None and hasattr(dbapi, "set_client_encoding"):
        dbapi.set_client_encoding("UTF8")
    op.execute(
        sa.text(
            "UPDATE presets SET system_prompt = :prompt WHERE slug = 'img2img'"
        ).bindparams(prompt=IMG2IMG_PRESET_PROMPT)
    )


def downgrade() -> None:
    pass
