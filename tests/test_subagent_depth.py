"""T034: глубина 2 успех, глубина 3 отказ, cancel каскадом на детей."""

from __future__ import annotations

import asyncio
import json
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.config import settings
from app.db import session as db_session
from app.db.models import MessageRole
from app.db.repositories import MessageRepository, SubagentRunRepository
from app.integrations.llm_client import LLMCompletion
from app.integrations.tool_executor import ToolExecutor
from app.services.agent.subagent.limits import can_spawn, depth_exceeded
from app.services.agent.subagent.roles import get_role_profile, role_may_spawn
from app.services.agent.subagent.runner import SubagentRunner
from app.services.conversation_tool_state import ConversationToolState
from tests.helpers import api_create_conversation


def test_can_spawn_depth_gate() -> None:
    assert settings.max_subagent_depth == 2
    assert can_spawn(0) is True
    assert can_spawn(1) is True
    assert can_spawn(2) is False
    assert depth_exceeded(2) is True
    assert depth_exceeded(1) is False


def test_general_may_spawn_only_below_max() -> None:
    d1 = get_role_profile("general", depth=1)
    assert d1.may_spawn is True
    assert "spawn_subagent" in d1.tool_names
    assert role_may_spawn("general", depth=1) is True

    d2 = get_role_profile("general", depth=2)
    assert d2.may_spawn is False
    assert "spawn_subagent" not in d2.tool_names
    assert role_may_spawn("general", depth=2) is False

    assert role_may_spawn("document", depth=1) is False
    assert "spawn_subagent" not in get_role_profile("document", depth=1).tool_names


def _parse_args(raw: str | dict) -> dict:
    if isinstance(raw, dict):
        return raw
    return json.loads(raw or "{}")


def _mock_nested_llm(*, hang_specialist: asyncio.Event | None = None) -> MagicMock:
    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(side_effect=_parse_args)
    spawned = {"n": 0}

    async def _complete(messages, **kwargs):
        tools = kwargs.get("tools") or []
        names = [t["function"]["name"] for t in tools]
        if "spawn_subagent" in names and spawned["n"] == 0:
            spawned["n"] += 1
            return LLMCompletion(
                content=None,
                tool_calls=[
                    {
                        "id": "call_spawn_specialist",
                        "type": "function",
                        "function": {
                            "name": "spawn_subagent",
                            "arguments": json.dumps(
                                {
                                    "role": "document",
                                    "task": "Extract quotes from the brief",
                                }
                            ),
                        },
                    }
                ],
                finish_reason="tool_calls",
            )
        if "spawn_subagent" in names:
            return LLMCompletion(
                content="Coordinator folded specialist result.",
                tool_calls=[],
                finish_reason="stop",
            )
        if hang_specialist is not None:
            hang_specialist.set()
            await asyncio.sleep(60)
        return LLMCompletion(
            content="Specialist quotes ready.",
            tool_calls=[],
            finish_reason="stop",
        )

    mock_llm.complete = AsyncMock(side_effect=_complete)
    mock_llm.resolve_model = AsyncMock(return_value="test-model")
    return mock_llm


async def _seed_user_message(conv_id: uuid.UUID, text: str) -> uuid.UUID:
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text=text,
        )
        await session.commit()
        return user_msg.id


@pytest.mark.asyncio
async def test_depth_two_general_spawns_specialist(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _seed_user_message(conv_id, "Delegate then specialize")

    executor = ToolExecutor(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        cancel_event=asyncio.Event(),
        llm=_mock_nested_llm(),
        tool_state=ConversationToolState(),
        subagent_depth=0,
    )
    result = await executor.run(
        "spawn_subagent",
        {"role": "general", "task": "Coordinate document specialist"},
    )
    payload = json.loads(result.content)
    assert payload["status"] == "succeeded"
    assert payload["depth"] == 1

    async with db_session.async_session_factory() as session:
        runs = await SubagentRunRepository(session).list_by_conversation_and_user_message(
            conv_id,
            user_id,
        )
        assert len(runs) == 2
        by_depth = {r.depth: r for r in runs}
        assert 1 in by_depth and 2 in by_depth
        worker = by_depth[1]
        specialist = by_depth[2]
        assert worker.parent_run_id is None
        assert specialist.parent_run_id == worker.id
        assert worker.role == "general"
        assert specialist.role == "document"
        assert worker.status == "succeeded"
        assert specialist.status == "succeeded"
        assert specialist.depth == 2


@pytest.mark.asyncio
async def test_depth_three_rejected_no_llm_and_no_row(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _seed_user_message(conv_id, "Too deep")

    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={})
    mock_llm.complete = AsyncMock(
        return_value=LLMCompletion(content="nope", tool_calls=[], finish_reason="stop"),
    )

    parent_id = uuid.uuid4()
    executor = ToolExecutor(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        cancel_event=asyncio.Event(),
        llm=mock_llm,
        tool_state=ConversationToolState(),
        subagent_depth=2,
        subagent_run_id=parent_id,
        subagent_role="general",
    )
    result = await executor.run(
        "spawn_subagent",
        {"role": "document", "task": "Would be depth 3"},
    )
    payload = json.loads(result.content)
    assert payload["status"] == "rejected"
    assert payload.get("error") == "max_subagent_depth"
    mock_llm.complete.assert_not_awaited()

    runner = SubagentRunner(llm=mock_llm)
    fold = await runner.run(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        parent_depth=2,
        parent_run_id=parent_id,
        role="document",
        task="Would be depth 3 via runner",
        cancel_event=asyncio.Event(),
    )
    assert fold["status"] == "rejected"
    assert fold.get("error") == "max_subagent_depth"
    mock_llm.complete.assert_not_awaited()

    async with db_session.async_session_factory() as session:
        runs = await SubagentRunRepository(session).list_by_conversation_and_user_message(
            conv_id,
            user_id,
        )
        assert all(r.depth <= settings.max_subagent_depth for r in runs)
        assert not any(r.depth > 2 for r in runs)


@pytest.mark.asyncio
async def test_cancel_event_sets_children_cancelled(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _seed_user_message(conv_id, "Cancel the tree")

    cancel_event = asyncio.Event()
    specialist_started = asyncio.Event()
    executor = ToolExecutor(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        cancel_event=cancel_event,
        llm=_mock_nested_llm(hang_specialist=specialist_started),
        tool_state=ConversationToolState(),
        subagent_depth=0,
    )

    async def _cancel_when_nested() -> None:
        await specialist_started.wait()
        cancel_event.set()

    cancel_task = asyncio.create_task(_cancel_when_nested())
    result = await executor.run(
        "spawn_subagent",
        {"role": "general", "task": "Start specialist then stop"},
    )
    await cancel_task
    payload = json.loads(result.content)
    assert payload["status"] == "cancelled"

    async with db_session.async_session_factory() as session:
        runs = await SubagentRunRepository(session).list_by_conversation_and_user_message(
            conv_id,
            user_id,
        )
        assert len(runs) == 2
        assert {r.depth for r in runs} == {1, 2}
        assert all(r.status == "cancelled" for r in runs)
        worker = next(r for r in runs if r.depth == 1)
        child = next(r for r in runs if r.depth == 2)
        assert child.parent_run_id == worker.id
