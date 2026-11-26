"""ack/done приходят после durable commit, проверка независимым читателем."""

import asyncio
import uuid
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import event

from app.config import settings
from app.db import session as db_session
from app.db.models import MessageRole
from app.db.repositories import MessageRepository
from app.integrations.llm_client import LLMCompletion
from app.integrations.tool_executor import ToolExecutor, ToolResult
from app.services.agent import message_persister as persister
from app.services.agent_orchestrator import AgentOrchestrator
from tests.helpers import api_create_conversation


@pytest.fixture
def title_finished(monkeypatch):
    finished = asyncio.Event()
    original = persister.open_turn_session

    @asynccontextmanager
    async def tracked():
        try:
            async with original() as session:
                yield session
        finally:
            finished.set()

    monkeypatch.setattr(persister, "open_turn_session", tracked)
    monkeypatch.setattr(
        persister, "maybe_generate_conversation_title", AsyncMock(return_value=None)
    )
    return finished


@pytest.mark.parametrize("regenerate", [False, True])
@pytest.mark.parametrize("overflow", [False, True])
async def test_turn_events_are_visible_to_independent_reader(
    client, test_conv_title, monkeypatch, title_finished, regenerate, overflow
):
    conv = await api_create_conversation(client, test_conv_title)
    cid = uuid.UUID(conv["id"])
    source_id, old_id = None, None
    if regenerate:
        async with db_session.async_session_factory() as session:
            repo = MessageRepository(session)
            user = await repo.create(
                conversation_id=cid, role=MessageRole.USER, content_text="old user"
            )
            old = await repo.create(
                conversation_id=cid, role=MessageRole.ASSISTANT, content_text="old answer"
            )
            source_id, old_id = user.id, old.id
            await session.commit()
    llm = MagicMock()
    if overflow:
        monkeypatch.setattr(settings, "max_tool_rounds", 1)
        completion = LLMCompletion(
            content=None,
            tool_calls=[
                {
                    "id": "audit-tool",
                    "type": "function",
                    "function": {"name": "web_search", "arguments": '{"query":"audit"}'},
                }
            ],
            finish_reason="tool_calls",
        )
        llm.parse_tool_arguments.return_value = {"query": "audit"}
        monkeypatch.setattr(
            ToolExecutor,
            "run",
            AsyncMock(return_value=ToolResult(content="audit result", image_urls=[])),
        )
    else:
        completion = LLMCompletion(content="durable answer", finish_reason="stop")
    llm.complete_with_stream = AsyncMock(return_value=completion)
    events = []

    async def emit(kind, payload):
        if kind not in ["ack", "done"]:
            return
        key = "user_message_id" if kind == "ack" else "assistant_message_id"
        async with db_session.async_session_factory() as reader:
            repo = MessageRepository(reader)
            row = await repo.get_by_id(uuid.UUID(payload[key]))
            assert row is not None, kind + " arrived before durable record"
            if kind == "done":
                assert not (row.content_json or {}).get("streaming")
            if old_id is not None:
                old = await repo.get_by_id(old_id)
                if kind == "ack":
                    assert old is not None, "Старый ответ должен сохраняться до нового результата"
                else:
                    assert old is None, "Замена ответа должна быть сохранена до done"
        events.append(kind)

    orchestrator = AgentOrchestrator(llm=llm)
    if regenerate:
        await orchestrator.run_regenerate_turn(cid, source_id, emit, asyncio.Event())
    else:
        await orchestrator.run_conversation_turn(cid, "new user", [], emit, asyncio.Event())
    assert events == ["ack", "done"]
    await asyncio.wait_for(title_finished.wait(), 2)


async def test_done_helper_commits_before_event(client, test_conv_title, title_finished):
    conv = await api_create_conversation(client, test_conv_title)
    cid = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        assistant = await MessageRepository(session).create(
            conversation_id=cid, role=MessageRole.ASSISTANT, content_text="final"
        )

        async def emit(kind, payload):
            assert kind == "done"
            async with db_session.async_session_factory() as reader:
                assert await MessageRepository(reader).get_by_id(assistant.id) is not None

        await persister.emit_turn_done(session, cid, assistant, emit, llm_client=MagicMock())
    await asyncio.wait_for(title_finished.wait(), 2)


async def test_done_commit_failure_emits_nothing(client, test_conv_title, title_finished):
    conv = await api_create_conversation(client, test_conv_title)
    cid = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        assistant = await MessageRepository(session).create(
            conversation_id=cid, role=MessageRole.ASSISTANT, content_text="not durable"
        )

        def fail(_):
            raise RuntimeError("injected commit failure")

        event.listen(session.sync_session, "before_commit", fail, once=True)
        emit = AsyncMock()
        with pytest.raises(RuntimeError, match="injected"):
            await persister.emit_turn_done(session, cid, assistant, emit, llm_client=MagicMock())
        emit.assert_not_awaited()
        assert not title_finished.is_set()
        await session.rollback()


async def test_anti_loop_done_is_durable_without_post_done_commit(
    client, test_conv_title, title_finished, monkeypatch
):
    from app.services.agent import tool_call_handler as tools
    from app.services.turn_context import TurnContext

    conv = await api_create_conversation(client, test_conv_title)
    cid = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        user = await MessageRepository(session).create(
            conversation_id=cid, role=MessageRole.USER, content_text="audit"
        )
        uid = user.id
        await session.commit()
    events = []
    original = tools.open_turn_session

    @asynccontextmanager
    async def watched_session():
        async with original() as session:
            commit = session.commit

            async def tracked_commit():
                assert "done" not in events, "redundant post-done commit"
                await commit()

            session.commit = tracked_commit
            yield session

    monkeypatch.setattr(tools, "open_turn_session", watched_session)

    async def emit(kind, payload):
        assert kind == "done"
        async with db_session.async_session_factory() as reader:
            assert (
                await MessageRepository(reader).get_by_id(
                    uuid.UUID(payload["assistant_message_id"])
                )
                is not None
            )
        events.append(kind)

    ctx = TurnContext(
        conversation_id=cid,
        user_message_id=uid,
        emit=emit,
        cancel_event=asyncio.Event(),
        llm_model=None,
        llm_messages=[],
        tool_calls_meta=[{"id": "audit"}],
    )
    result = await tools.complete_turn_after_anti_loop(
        ctx=ctx, llm_client=MagicMock(), reasoning=None
    )
    assert result is not None
    assert events == ["done"]
    await asyncio.wait_for(title_finished.wait(), 2)
