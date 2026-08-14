"""T016: spawn_subagent возвращает только свёртку; простой ход не пишет subagent_runs."""

from __future__ import annotations

import asyncio
import json
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.db import session as db_session
from app.db.models import MessageRole
from app.db.repositories import MessageRepository, SubagentRunRepository
from app.integrations.llm_client import LLMCompletion
from app.integrations.tool_executor import ToolExecutor
from app.services.agent_orchestrator import AgentOrchestrator
from app.services.conversation_tool_state import ConversationToolState
from tests.helpers import api_create_conversation


def _mock_worker_llm(text: str = "Folded worker summary.") -> MagicMock:
    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={})
    mock_llm.complete = AsyncMock(
        return_value=LLMCompletion(
            content=text,
            tool_calls=[],
            finish_reason="stop",
        )
    )
    mock_llm.resolve_model = AsyncMock(return_value="test-model")
    return mock_llm


@pytest.mark.asyncio
async def test_spawn_returns_fold_only_without_trace(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])

    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Please summarize the document",
        )
        await session.commit()
        user_id = user_msg.id

    mock_llm = _mock_worker_llm("Document covers LAN chat architecture.")
    executor = ToolExecutor(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        cancel_event=asyncio.Event(),
        llm=mock_llm,
        tool_state=ConversationToolState(),
        subagent_depth=0,
    )
    result = await executor.run(
        "spawn_subagent",
        {
            "role": "document",
            "task": "Summarize the attachment for the coordinator",
            "brief": "Operator asked for a short summary",
        },
    )
    payload = json.loads(result.content)
    assert "trace_json" not in payload
    assert "trace_json" not in result.content
    assert payload["status"] == "succeeded"
    assert payload["role"] == "document"
    assert payload["depth"] == 1
    assert payload["truncated"] is False
    assert "summary" in payload
    assert len(result.content) <= 4096
    mock_llm.complete.assert_awaited()

    async with db_session.async_session_factory() as session:
        runs = await SubagentRunRepository(session).list_by_conversation_and_user_message(
            conv_id,
            user_id,
        )
        assert len(runs) == 1
        assert runs[0].status == "succeeded"
        assert runs[0].trace_json is not None
        assert "rounds" in runs[0].trace_json
        assert runs[0].result_json is not None
        assert "trace_json" not in (runs[0].result_json or {})


@pytest.mark.asyncio
async def test_simple_turn_does_not_insert_subagent_runs(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])

    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={})
    mock_llm.complete_with_stream = AsyncMock(
        return_value=LLMCompletion(
            content="2+2=4",
            tool_calls=[],
            finish_reason="stop",
        )
    )
    orchestrator = AgentOrchestrator(llm=mock_llm)
    emit = AsyncMock()
    result = await orchestrator.run_conversation_turn(
        conv_id,
        "Сколько будет 2+2?",
        [],
        emit,
        asyncio.Event(),
    )
    assert "4" in result.assistant_text

    system_messages = [
        m
        for call in mock_llm.complete_with_stream.await_args_list
        for m in call.args[0]
        if m.get("role") == "system"
    ]
    assert system_messages
    assert "spawn_subagent" in system_messages[0]["content"]

    async with db_session.async_session_factory() as session:
        runs = await SubagentRunRepository(session).list_by_conversation_and_user_message(
            conv_id,
            result.user_message.id,
        )
        assert runs == []


@pytest.mark.asyncio
async def test_mcp_spawn_uses_inprocess_handler_not_http() -> None:
    import inspect

    from app.integrations import mcp_server

    source = inspect.getsource(mcp_server._spawn_subagent_inprocess)
    assert "handle_spawn_subagent" in source
    assert "httpx" not in source
    assert "requests." not in source
    tools = await mcp_server.mcp.list_tools()
    names = {t.name for t in tools}
    assert "spawn_subagent" in names
    assert "fetch_url" in names
    assert "search_conversation_documents" in names
    assert "web_search" in names
    net_source = inspect.getsource(mcp_server.register_subagent_network_tools)
    assert "handle_fetch_url" in net_source
    assert "handle_search_conversation_documents" in net_source
    assert "handle_web_search" in net_source
    assert "httpx" not in net_source
    helper_source = inspect.getsource(mcp_server._run_inprocess_handler)
    assert "handle_" in helper_source or "handler(" in helper_source
    assert "httpx" not in helper_source


def test_handler_uses_shared_subagent_slot_semaphore() -> None:
    import inspect

    from app.integrations.tools import handlers

    source = inspect.getsource(handlers.handle_spawn_subagent)
    assert "acquire_subagent_slot" in source
    assert "executor._subagent_slot" in source
    assert "slot_held=True" in source


def _parse_args(raw: str | dict) -> dict:
    if isinstance(raw, dict):
        return raw
    return json.loads(raw or "{}")


async def _seed_user(conv_id: uuid.UUID, text: str) -> uuid.UUID:
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text=text,
        )
        await session.commit()
        return user_msg.id


def _task_keyed_llm() -> MagicMock:
    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(side_effect=_parse_args)

    async def _complete(messages, **kwargs):
        user = str(messages[-1].get("content") or "")
        if "FAILME" in user:
            from app.integrations.llm_client import LLMError

            raise LLMError("forced sibling failure")
        label = "alpha" if "ALPHA" in user else "beta" if "BETA" in user else "ok"
        return LLMCompletion(
            content=f"unique-summary-{label}",
            tool_calls=[],
            finish_reason="stop",
        )

    mock_llm.complete = AsyncMock(side_effect=_complete)
    mock_llm.resolve_model = AsyncMock(return_value="test-model")
    return mock_llm


@pytest.mark.asyncio
async def test_parallel_spawn_two_independent_runs(
    client,
    test_conv_title: str,
) -> None:
    from app.services.agent.subagent.limits import make_subagent_slot

    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _seed_user(conv_id, "Two independent jobs")
    slot = make_subagent_slot(2)
    executor = ToolExecutor(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        cancel_event=asyncio.Event(),
        llm=_task_keyed_llm(),
        tool_state=ConversationToolState(),
        subagent_depth=0,
        subagent_slot=slot,
    )
    first, second = await asyncio.gather(
        executor.run(
            "spawn_subagent",
            {"role": "document", "task": "ALPHA summarize one"},
        ),
        executor.run(
            "spawn_subagent",
            {"role": "web", "task": "BETA fetch the other"},
        ),
    )
    p1 = json.loads(first.content)
    p2 = json.loads(second.content)
    assert p1["status"] == "succeeded"
    assert p2["status"] == "succeeded"
    assert p1["summary"] != p2["summary"]
    assert "unique-summary-alpha" in p1["summary"]
    assert "unique-summary-beta" in p2["summary"]
    assert p1["run_id"] != p2["run_id"]

    async with db_session.async_session_factory() as session:
        runs = await SubagentRunRepository(session).list_by_conversation_and_user_message(
            conv_id,
            user_id,
        )
        assert len(runs) == 2
        summaries = {r.result_json["summary"] for r in runs if r.result_json}
        assert summaries == {p1["summary"], p2["summary"]}


@pytest.mark.asyncio
async def test_slot_wait_then_succeed(
    client,
    test_conv_title: str,
) -> None:
    from app.services.agent.subagent.limits import make_subagent_slot

    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _seed_user(conv_id, "Wait for a slot")
    slot = make_subagent_slot(1)
    first_started = asyncio.Event()
    release_first = asyncio.Event()

    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(side_effect=_parse_args)

    async def _complete(messages, **kwargs):
        user = str(messages[-1].get("content") or "")
        if "FIRST" in user:
            first_started.set()
            await release_first.wait()
            return LLMCompletion(
                content="first-done",
                tool_calls=[],
                finish_reason="stop",
            )
        return LLMCompletion(
            content="second-done",
            tool_calls=[],
            finish_reason="stop",
        )

    mock_llm.complete = AsyncMock(side_effect=_complete)
    mock_llm.resolve_model = AsyncMock(return_value="test-model")
    executor = ToolExecutor(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        cancel_event=asyncio.Event(),
        llm=mock_llm,
        tool_state=ConversationToolState(),
        subagent_depth=0,
        subagent_slot=slot,
    )

    t1 = asyncio.create_task(
        executor.run("spawn_subagent", {"role": "document", "task": "FIRST hold slot"}),
    )
    await first_started.wait()
    t2 = asyncio.create_task(
        executor.run("spawn_subagent", {"role": "document", "task": "SECOND waits"}),
    )
    await asyncio.sleep(0.05)
    assert not t2.done()
    release_first.set()
    r1, r2 = await asyncio.gather(t1, t2)
    assert json.loads(r1.content)["status"] == "succeeded"
    assert json.loads(r2.content)["status"] == "succeeded"
    assert "first-done" in json.loads(r1.content)["summary"]
    assert "second-done" in json.loads(r2.content)["summary"]


@pytest.mark.asyncio
async def test_slot_reject_when_full(
    client,
    test_conv_title: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services.agent.subagent.limits import make_subagent_slot

    monkeypatch.setattr(
        "app.services.agent.subagent.limits.slot_wait_timeout_sec",
        lambda: 0.15,
    )
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _seed_user(conv_id, "Slot full")
    slot = make_subagent_slot(1)
    hold = asyncio.Event()
    first_started = asyncio.Event()

    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(side_effect=_parse_args)

    async def _complete(messages, **kwargs):
        first_started.set()
        await hold.wait()
        return LLMCompletion(content="held", tool_calls=[], finish_reason="stop")

    mock_llm.complete = AsyncMock(side_effect=_complete)
    mock_llm.resolve_model = AsyncMock(return_value="test-model")
    executor = ToolExecutor(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        cancel_event=asyncio.Event(),
        llm=mock_llm,
        tool_state=ConversationToolState(),
        subagent_depth=0,
        subagent_slot=slot,
    )
    holder = asyncio.create_task(
        executor.run("spawn_subagent", {"role": "document", "task": "occupy slot"}),
    )
    await first_started.wait()
    rejected = await executor.run(
        "spawn_subagent",
        {"role": "document", "task": "should be rejected"},
    )
    payload = json.loads(rejected.content)
    assert payload["status"] == "rejected"
    assert payload.get("error") == "slot_limit"
    hold.set()
    held = await holder
    assert json.loads(held.content)["status"] == "succeeded"

    async with db_session.async_session_factory() as session:
        runs = await SubagentRunRepository(session).list_by_conversation_and_user_message(
            conv_id,
            user_id,
        )
        statuses = {r.status for r in runs}
        assert "rejected" in statuses
        assert "succeeded" in statuses
        rejected_run = next(r for r in runs if r.status == "rejected")
        ok_run = next(r for r in runs if r.status == "succeeded")
        assert rejected_run.result_json is not None
        assert ok_run.result_json is not None
        assert rejected_run.result_json.get("error") == "slot_limit"
        assert ok_run.result_json.get("status") == "succeeded"


@pytest.mark.asyncio
async def test_partial_success_does_not_overwrite_sibling(
    client,
    test_conv_title: str,
) -> None:
    from app.services.agent.subagent.limits import make_subagent_slot

    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _seed_user(conv_id, "Partial success")
    slot = make_subagent_slot(2)
    executor = ToolExecutor(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        cancel_event=asyncio.Event(),
        llm=_task_keyed_llm(),
        tool_state=ConversationToolState(),
        subagent_depth=0,
        subagent_slot=slot,
    )
    ok, bad = await asyncio.gather(
        executor.run(
            "spawn_subagent",
            {"role": "document", "task": "ALPHA keep this result"},
        ),
        executor.run(
            "spawn_subagent",
            {"role": "document", "task": "FAILME boom"},
        ),
    )
    ok_payload = json.loads(ok.content)
    bad_payload = json.loads(bad.content)
    assert ok_payload["status"] == "succeeded"
    assert "unique-summary-alpha" in ok_payload["summary"]
    assert bad_payload["status"] == "failed"
    assert ok_payload["run_id"] != bad_payload["run_id"]

    async with db_session.async_session_factory() as session:
        runs = await SubagentRunRepository(session).list_by_conversation_and_user_message(
            conv_id,
            user_id,
        )
        assert len(runs) == 2
        by_status = {r.status: r for r in runs}
        assert "succeeded" in by_status
        assert "failed" in by_status
        success_json = by_status["succeeded"].result_json or {}
        failed_json = by_status["failed"].result_json or {}
        assert success_json.get("status") == "succeeded"
        assert "unique-summary-alpha" in (success_json.get("summary") or "")
        assert failed_json.get("status") == "failed"
        assert success_json.get("run_id") != failed_json.get("run_id")
        assert success_json.get("summary") != failed_json.get("summary")
