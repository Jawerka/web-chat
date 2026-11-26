from __future__ import annotations

import asyncio
import os
import uuid
from urllib.parse import urlparse

import pytest


@pytest.mark.load
@pytest.mark.asyncio
async def test_mcp_postgres_document_and_sd_calls_while_chat_active(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw_url = os.getenv("MCP_TEST_POSTGRES_URL")
    if not raw_url:
        pytest.skip("MCP_TEST_POSTGRES_URL is not configured")
    parsed = urlparse(raw_url)
    database = parsed.path.lstrip("/")
    assert database.startswith("web_chat_mcp_test_"), "refusing non-test database"
    assert parsed.hostname in {None, "localhost", "127.0.0.1", "::1"}

    from app.db import session as db_session
    from app.db.models import Base
    from app.integrations import document_tools, mcp_loop
    from app.integrations.document_tools import _extract_text_async
    from app.integrations.tool_executor import ToolExecutor

    await db_session.dispose_database()
    db_session.configure_database(raw_url)
    monkeypatch.setattr(document_tools, "async_session_factory", db_session.async_session_factory)
    assert db_session.engine is not None
    async with db_session.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    mcp_loop.set_main_loop(asyncio.get_running_loop())
    active_chat = asyncio.Event()
    release_chat = asyncio.Event()

    async def hold_chat_db_session() -> None:
        async with db_session.async_session_factory() as session:
            await session.execute(__import__("sqlalchemy").text("SELECT 1"))
            active_chat.set()
            await release_chat.wait()

    chat_task = asyncio.create_task(hold_chat_db_session())
    try:
        await active_chat.wait()
        document_result = await mcp_loop.run_on_main_loop(
            _extract_text_async(str(uuid.uuid4()), 100),
        )
        assert "Вложение не найдено" in document_result

        interrupt_calls: list[str] = []
        monkeypatch.setattr(
            "app.integrations.tool_executor.sd_interrupt",
            lambda session, base: interrupt_calls.append(base) or True,
        )
        executor = ToolExecutor(cancel_event=asyncio.Event())
        await executor._request_sd_interrupt(None)
        assert len(interrupt_calls) == 1
    finally:
        release_chat.set()
        await chat_task
        mcp_loop.clear_main_loop()
        await db_session.dispose_database()
