"""Live-preview turn safety: status broadcast must not abort a turn."""

from __future__ import annotations

import asyncio
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.api.websocket import _make_turn_emit
from app.db import session as db_session
from app.db.models import MessageRole
from app.db.repositories import MessageRepository
from app.services.agent.tool_call_handler import complete_turn_after_anti_loop
from app.services.turn_context import TurnContext
from tests.helpers import api_create_conversation


@pytest.mark.asyncio
async def test_emit_ack_survives_broadcast_generation_update_error() -> None:
    """Сбой generation_update после ack не должен ронять ход."""
    conv_id = uuid.uuid4()
    emit = _make_turn_emit(conv_id)
    with (
        patch("app.api.websocket.manager.send_json", new_callable=AsyncMock) as send_json,
        patch(
            "app.api.websocket.broadcast_generation_update",
            new_callable=AsyncMock,
            side_effect=RuntimeError("status fanout failed"),
        ) as broadcast,
    ):
        await emit("ack", {"user_message_id": str(uuid.uuid4())})
        send_json.assert_awaited_once()
        broadcast.assert_awaited_once()


@pytest.mark.asyncio
async def test_anti_loop_persists_image_asset_ids(client, test_conv_title) -> None:
    """После лимита generate_image сохранённые image_asset_ids остаются в ответе."""
    conv = await api_create_conversation(client, test_conv_title)
    cid = uuid.UUID(conv["id"])
    asset_id = str(uuid.uuid4())
    emit = AsyncMock()

    async with db_session.async_session_factory() as session:
        msg_repo = MessageRepository(session)
        user = await msg_repo.create(
            conversation_id=cid,
            role=MessageRole.USER,
            content_text="draw a cat",
        )
        await session.commit()
        user_id = user.id

    ctx = TurnContext(
        conversation_id=cid,
        user_message_id=user_id,
        emit=emit,
        cancel_event=asyncio.Event(),
        llm_model="test-model",
        llm_messages=[],
        all_image_urls=[f"/media/asset/{asset_id}"],
        all_image_asset_ids=[asset_id],
        tool_calls_meta=[{"name": "generate_image"}],
    )
    result = await complete_turn_after_anti_loop(
        ctx=ctx,
        llm_client=MagicMock(),
        reasoning=None,
        overflow_note="Достигнут лимит generate_image.",
    )
    assert result is not None
    stored_ids = (result.assistant_message.content_json or {}).get("image_asset_ids")
    assert stored_ids == [asset_id]

    listed = await client.get(f"/api/conversations/{cid}/messages")
    assert listed.status_code == 200
    assistants = [m for m in listed.json() if m.get("role") == "assistant"]
    assert assistants
    payload = assistants[-1].get("content_json") or assistants[-1]
    ids = payload.get("image_asset_ids") if isinstance(payload, dict) else None
    if ids is None:
        ids = assistants[-1].get("image_asset_ids")
    assert ids == [asset_id]
    emit.assert_any_await("done", {"assistant_message_id": str(result.assistant_message.id)})
