"""done must unlock UI before optional conversation title LLM call."""

from __future__ import annotations

import asyncio
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.agent import message_persister as mp


@pytest.mark.asyncio
async def test_emit_turn_done_sends_done_before_scheduling_title() -> None:
    events: list[tuple[str, dict]] = []

    async def emit(event_type: str, payload: dict) -> None:
        events.append((event_type, payload))

    assistant = SimpleNamespace(id=uuid.uuid4())
    conv_id = uuid.uuid4()
    title_started = asyncio.Event()
    title_gate = asyncio.Event()

    async def slow_title(*_a, **_k):
        title_started.set()
        await title_gate.wait()
        return "Заголовок после done"

    created: list[asyncio.Task] = []
    real_create = asyncio.create_task

    def track_create(coro, *a, **k):
        task = real_create(coro, *a, **k)
        created.append(task)
        return task

    with (
        patch.object(mp, "maybe_generate_conversation_title", side_effect=slow_title),
        patch.object(mp, "open_turn_session") as ots,
        patch.object(mp, "turn_realtime") as tr,
        patch.object(mp.asyncio, "create_task", side_effect=track_create),
    ):
        tr.return_value.clear_progress = MagicMock()
        session_cm = AsyncMock()
        session_cm.__aenter__.return_value = MagicMock()
        session_cm.__aenter__.return_value.commit = AsyncMock()
        ots.return_value = session_cm

        durable_session = MagicMock()
        durable_session.commit = AsyncMock()
        await mp.emit_turn_done(
            durable_session,
            conv_id,
            assistant,
            emit,
            llm_client=MagicMock(),
            llm_model=None,
        )

        assert [e[0] for e in events] == ["done"]
        assert events[0][1]["assistant_message_id"] == str(assistant.id)
        assert created, "autotitle background task not scheduled"

        await asyncio.wait_for(title_started.wait(), timeout=2)
        title_gate.set()
        await asyncio.wait_for(created[0], timeout=2)

    assert [e[0] for e in events] == ["done", "conversation_title"]
    assert events[1][1]["conversation_title"] == "Заголовок после done"


@pytest.mark.asyncio
async def test_emit_turn_done_without_title_only_done() -> None:
    events: list[str] = []

    async def emit(event_type: str, payload: dict) -> None:
        events.append(event_type)

    created: list[asyncio.Task] = []
    real_create = asyncio.create_task

    def track_create(coro, *a, **k):
        task = real_create(coro, *a, **k)
        created.append(task)
        return task

    with (
        patch.object(
            mp,
            "maybe_generate_conversation_title",
            new=AsyncMock(return_value=None),
        ),
        patch.object(mp, "open_turn_session") as ots,
        patch.object(mp, "turn_realtime") as tr,
        patch.object(mp.asyncio, "create_task", side_effect=track_create),
    ):
        tr.return_value.clear_progress = MagicMock()
        session_cm = AsyncMock()
        session_cm.__aenter__.return_value = MagicMock()
        session_cm.__aenter__.return_value.commit = AsyncMock()
        ots.return_value = session_cm

        durable_session = MagicMock()
        durable_session.commit = AsyncMock()
        await mp.emit_turn_done(
            durable_session,
            uuid.uuid4(),
            SimpleNamespace(id=uuid.uuid4()),
            emit,
            llm_client=MagicMock(),
        )
        if created:
            await asyncio.wait_for(created[0], timeout=2)

    assert events == ["done"]
