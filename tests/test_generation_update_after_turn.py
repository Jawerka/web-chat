"""Hotfix: generation_update after clear_active_task, not with done while busy."""

from __future__ import annotations

import asyncio
import uuid
from unittest.mock import AsyncMock, patch

import pytest

from app.api.websocket import _GEN_PUSH, _make_turn_emit
from app.api.ws_manager import ConnectionManager


def test_done_not_in_gen_push() -> None:
    assert "done" not in _GEN_PUSH
    assert "ack" in _GEN_PUSH
    assert "tool_start" in _GEN_PUSH


@pytest.mark.asyncio
async def test_emit_done_does_not_broadcast_generation_update() -> None:
    conv_id = uuid.uuid4()
    emit = _make_turn_emit(conv_id)
    with (
        patch("app.api.websocket.manager.send_json", new_callable=AsyncMock) as send_json,
        patch(
            "app.api.websocket.broadcast_generation_update",
            new_callable=AsyncMock,
        ) as broadcast,
    ):
        await emit("done", {"assistant_message_id": str(uuid.uuid4())})
        send_json.assert_awaited_once()
        broadcast.assert_not_awaited()


@pytest.mark.asyncio
async def test_try_start_turn_broadcasts_in_progress_false_after_clear() -> None:
    """После завершения хода generation_update уходит при is_busy=False."""
    mgr = ConnectionManager()
    conv_id = uuid.uuid4()
    seen: list[bool] = []

    async def capture_broadcast(cid: uuid.UUID) -> None:
        seen.append(mgr.is_busy(cid))

    async def quick(_cancel: asyncio.Event) -> None:
        return

    with patch(
        "app.api.ws_events.broadcast_generation_update",
        new=capture_broadcast,
    ):
        assert mgr.try_start_turn(conv_id, quick, turn_kind="test") is True
        state = mgr._sessions[conv_id]
        assert state.active_task is not None
        await asyncio.wait_for(state.active_task, timeout=5.0)
        # Done-callback schedules create_task; yield so it runs.
        await asyncio.sleep(0)
        await asyncio.sleep(0)

    assert seen == [False]
    assert mgr.is_busy(conv_id) is False
