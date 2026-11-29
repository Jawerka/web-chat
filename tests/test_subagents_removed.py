"""Удалённые поверхности делегирования и сохранность старой истории."""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.api.messages import _message_out
from app.api.websocket import _handle_ws_message
from app.db.migrate import _archive_legacy_subagent_runs
from app.db.models import MessageRole
from app.integrations.mcp_server import mcp
from app.integrations.tool_executor import ToolExecutor


@pytest.mark.asyncio
async def test_mcp_hides_tools_without_authenticated_token():
    names = {tool.name for tool in await mcp.list_tools()}
    # FastMCP does not advertise protected tools until a valid session token is present.
    assert not names
    assert not names.intersection({"spawn_subagent", "fetch_url"})


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["spawn_subagent", "subagent_cancel", "subagent_retry"])
async def test_legacy_ws_controls_rejected_without_starting_turn(kind, monkeypatch):
    start = AsyncMock(side_effect=AssertionError("Не должен запускаться ход"))
    monkeypatch.setattr("app.api.websocket._start_background_turn", start)
    ws = AsyncMock()
    assert await _handle_ws_message(ws, uuid.uuid4(), {"type": kind})
    payload = ws.send_json.await_args.args[0]
    assert payload["type"] == "error"
    start.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["spawn_subagent", "fetch_url"])
async def test_removed_tools_never_execute(name):
    executor = ToolExecutor()
    executor._registry = SimpleNamespace(execute=AsyncMock())
    result = await executor.run(name, {})
    assert result.content
    assert not result.image_urls
    executor._registry.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_sqlite_archive_preserves_rows_and_is_idempotent(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'archive.sqlite'}")
    try:
        async with engine.begin() as conn:
            await conn.execute(
                text("CREATE TABLE subagent_runs (id TEXT PRIMARY KEY, payload TEXT)")
            )
            await conn.execute(text("INSERT INTO subagent_runs VALUES ('legacy', 'история')"))
            await _archive_legacy_subagent_runs(conn)
            await _archive_legacy_subagent_runs(conn)
            rows = (await conn.execute(text("SELECT * FROM subagent_runs_archive"))).all()
            assert rows == [("legacy", "история")]
            names = (
                (await conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'")))
                .scalars()
                .all()
            )
            assert "subagent_runs" not in names
    finally:
        await engine.dispose()


@pytest.mark.parametrize("override", [False, True])
def test_history_omits_dead_tree_but_preserves_content(override):
    payload = {
        "subagents": [{"id": "old"}],
        "active_subagents": 1,
        "web_sources": [{"url": "https://example.com"}],
    }
    message = SimpleNamespace(
        id=uuid.uuid4(),
        conversation_id=uuid.uuid4(),
        role=MessageRole.ASSISTANT,
        content_text="Ответ",
        content_json=payload,
        created_at=datetime.now(UTC),
    )
    result = _message_out(message, **({"content_json": payload} if override else {}))
    assert result.content_text == "Ответ"
    assert result.content_json == {"web_sources": payload["web_sources"]}
    assert "subagents" in message.content_json
