"""P2.1: Alembic upgrade на пустой SQLite."""

from __future__ import annotations

import asyncio
import os

import pytest
from sqlalchemy import text

from app.db.alembic_runner import run_alembic_upgrade
from app.db.session import configure_database, dispose_database, init_db
from tests.safety import safe_configure_database


@pytest.mark.asyncio
async def test_alembic_upgrade_creates_tables(tmp_path) -> None:
    """Alembic DDL is verified on PostgreSQL; SQLite uses init_db/create_all."""
    db_url = os.getenv("MCP_TEST_POSTGRES_URL")
    if not db_url:
        pytest.skip("MCP_TEST_POSTGRES_URL must name a dedicated test database")
    from sqlalchemy.engine import make_url

    parsed = make_url(db_url)
    assert (parsed.database or "").startswith("web_chat_mcp_test_"), (
        "refusing non-test PostgreSQL database"
    )
    assert parsed.host in {None, "localhost", "127.0.0.1", "::1"}

    await dispose_database()
    configure_database(db_url)
    await asyncio.to_thread(run_alembic_upgrade, "head", database_url=db_url)

    from app.db import session as db_session

    async with db_session.async_session_factory() as session:
        result = await session.execute(
            text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'",
            ),
        )
        tables = {row[0] for row in result.fetchall()}
    assert "conversations" in tables
    assert "messages" in tables
    assert "media_assets" in tables
    await dispose_database()


@pytest.mark.asyncio
async def test_init_db_sqlite_still_uses_create_all(tmp_path) -> None:
    """LAN SQLite: create_all + migrate.py без обязательного alembic stamp."""
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'init.sqlite'}"
    await dispose_database()
    safe_configure_database(db_url)
    configure_database(db_url)
    await init_db()
    from app.db import session as db_session

    async with db_session.async_session_factory() as session:
        result = await session.execute(text("SELECT COUNT(*) FROM presets"))
        assert (result.scalar() or 0) >= 1
    await dispose_database()


@pytest.mark.asyncio
async def test_legacy_sqlite_turn_draft_migration_is_idempotent(tmp_path) -> None:
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db.migrate import _migrate_turn_draft_durability

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.sqlite'}")
    async with engine.begin() as conn:
        await conn.execute(
            text("CREATE TABLE messages (id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL)")
        )
        await conn.execute(
            text("CREATE TABLE attachments (id TEXT PRIMARY KEY, conversation_id TEXT)")
        )
        await _migrate_turn_draft_durability(conn)
        await _migrate_turn_draft_durability(conn)
        message_columns = await conn.execute(text("PRAGMA table_info(messages)"))
        attachment_columns = await conn.execute(text("PRAGMA table_info(attachments)"))
        assert "client_message_id" in {row[1] for row in message_columns.fetchall()}
        assert "draft_id" in {row[1] for row in attachment_columns.fetchall()}
        indexes = await conn.execute(text("PRAGMA index_list(messages)"))
        assert "uq_messages_conversation_client_id" in {row[1] for row in indexes.fetchall()}
    await engine.dispose()


def test_postgres_subagent_archive_roundtrip_preserves_rows():
    """Настоящий PostgreSQL DDL сохраняет архив при upgrade и downgrade."""
    import importlib.util
    from pathlib import Path

    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine
    from sqlalchemy.engine import make_url

    from app.db.url import alembic_database_url

    url = os.getenv("MCP_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Требуется отдельный тестовый PostgreSQL")
    parsed = make_url(url)
    assert (parsed.database or "").startswith("web_chat_mcp_test_")
    assert parsed.host in {None, "localhost", "127.0.0.1", "::1"}
    path = Path(__file__).resolve().parents[1] / "alembic/versions/f7b8c9d0e1f2_remove_subagents.py"
    spec = importlib.util.spec_from_file_location("remove_subagents_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine(alembic_database_url(url))
    try:
        with engine.begin() as connection:
            # Временные таблицы перекрывают public только в этой сессии.
            connection.execute(
                text("CREATE TEMP TABLE conversations (id TEXT, subagents_enabled BOOLEAN)")
            )
            connection.execute(text("CREATE TEMP TABLE subagent_runs (id TEXT, payload JSONB)"))
            connection.execute(text("INSERT INTO conversations VALUES ('chat', true)"))
            connection.execute(
                text("INSERT INTO subagent_runs VALUES ('old', '{\"text\": \"история\"}')")
            )
            with Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()
                rows = connection.execute(text("SELECT * FROM pg_temp.subagent_runs_archive")).all()
                assert rows == [("old", {"text": "история"})]
                migration.downgrade()
                assert connection.execute(text("SELECT * FROM pg_temp.subagent_runs")).all() == rows
                assert (
                    connection.execute(
                        text("SELECT subagents_enabled FROM pg_temp.conversations")
                    ).scalar()
                    is False
                )
    finally:
        engine.dispose()
