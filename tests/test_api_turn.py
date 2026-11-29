"""REST POST /turn для внешних интеграций."""

from __future__ import annotations

import asyncio
import uuid
from unittest.mock import AsyncMock, patch

import pytest

from tests.helpers import api_create_conversation


@pytest.mark.asyncio
async def test_start_turn_returns_202(client, test_conv_title: str) -> None:
    from app.api.ws_manager import manager

    conv = await api_create_conversation(client, test_conv_title)
    conv_id = conv["id"]
    release_turn = asyncio.Event()

    async def hold_turn(*_args, **_kwargs) -> None:
        await release_turn.wait()

    with patch(
        "app.api.websocket.AgentOrchestrator.run_conversation_turn",
        new=hold_turn,
    ), patch(
        "app.api.ws_events.broadcast_generation_update",
        new=AsyncMock(),
    ) as broadcast_update:
        resp = await client.post(
            f"/api/conversations/{conv_id}/turn",
            json={"text": "из внешнего API", "attachment_ids": []},
        )
        # The endpoint returns before its background turn finishes. Join it so
        # its done-callback cannot outlive the test DB event loop.
        turn_task = manager._sessions[uuid.UUID(conv_id)].active_task
        assert turn_task is not None
        release_turn.set()
        await turn_task
        await asyncio.sleep(0)
        broadcast_update.assert_awaited_once()
    assert resp.status_code == 202
    assert resp.json()["status"] == "started"
    assert resp.json()["conversation_id"] == conv_id


@pytest.mark.asyncio
async def test_start_turn_busy_409(client, test_conv_title: str) -> None:
    from app.api.ws_manager import manager

    conv = await api_create_conversation(client, test_conv_title)
    conv_id = conv["id"]
    cid = uuid.UUID(conv_id)

    async def hang(_ce):
        await asyncio.sleep(60)

    task = asyncio.create_task(hang(manager.reset_cancel(cid)))
    manager.set_active_task(cid, task)
    try:
        resp = await client.post(
            f"/api/conversations/{conv_id}/turn",
            json={"text": "должно быть занято"},
        )
        assert resp.status_code == 409
    finally:
        manager.cancel_turn(cid)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        manager.clear_active_task(cid)
