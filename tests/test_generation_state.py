"""Тесты состояния генерации и черновика при tool round."""

from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest

from app.api.ws_manager import manager
from app.db import session as db_session
from app.db.models import MessageRole
from app.db.repositories import ConversationRepository, MessageRepository, PresetRepository
from app.db.session import dispose_database, init_db
from app.services.generation_state import get_generation_state
from app.services.streaming_draft import AssistantStreamDraft
from tests.safety import assert_not_using_production_database, safe_configure_database


@pytest.mark.asyncio
async def test_generation_status_includes_phase_from_draft(
    tmp_path,
    repo_conv_title: str,
) -> None:
    """get_generation_state возвращает phase/active_tool из content_json черновика."""
    await dispose_database()
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'phase.sqlite'}"
    safe_configure_database(db_url)
    await init_db()
    assert_not_using_production_database()

    async with db_session.async_session_factory() as session:
        preset_repo = PresetRepository(session)
        preset = await preset_repo.get_default()
        assert preset is not None
        conv_repo = ConversationRepository(session)
        conversation = await conv_repo.create(title=repo_conv_title, preset_id=preset.id)
        msg_repo = MessageRepository(session)
        draft = await msg_repo.create(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content_text="",
            content_json={
                "streaming": True,
                "phase": "tool",
                "active_tool": "generate_image",
                "images": [],
            },
        )
        await session.commit()
        conv_id = conversation.id
        draft_id = draft.id

    manager.clear_streaming_message(conv_id)
    preview = "data:image/webp;base64,frame"
    manager.set_progress(
        conv_id,
        {
            "stage": "sd_render",
            "label": "Рисую изображение",
            "detail": "шаг 4/20",
            "percent": 20,
            "preview": preview,
        },
    )
    with patch.object(manager, "is_busy", return_value=True):
        async with db_session.async_session_factory() as session:
            state = await get_generation_state(session, conv_id)

    assert state["in_progress"] is True
    assert state["phase"] == "tool"
    assert state["active_tool"] == "generate_image"
    assert state["streaming_message_id"] == str(draft_id)
    assert state["progress_preview"] == preview
    manager.clear_progress(conv_id)


@pytest.mark.asyncio
async def test_stream_draft_enter_tool_round_keeps_message(
    tmp_path,
    repo_conv_title: str,
) -> None:
    """enter_tool_round не удаляет черновик, add_images сохраняет URL."""
    await dispose_database()
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'draft.sqlite'}"
    safe_configure_database(db_url)
    await init_db()
    assert_not_using_production_database()

    emitted: list[tuple[str, dict]] = []

    async def emit(event_type: str, payload: dict) -> None:
        emitted.append((event_type, payload))

    async with db_session.async_session_factory() as session:
        preset_repo = PresetRepository(session)
        preset = await preset_repo.get_default()
        assert preset is not None
        conv_repo = ConversationRepository(session)
        conversation = await conv_repo.create(title=repo_conv_title, preset_id=preset.id)

        conv_id = conversation.id
        await session.commit()

    draft = AssistantStreamDraft(conv_id, emit)
    await draft.on_delta("Привет")
    await draft.enter_tool_round(active_tool="generate_image")
    cj = draft._content_json()
    assert cj.get("phase") == "tool"
    await draft.on_delta(" мир")
    assert draft.text == "Привет мир"
    await draft.add_images(
        ["/media/asset/550e8400-e29b-41d4-a716-446655440000"],
        ["550e8400-e29b-41d4-a716-446655440000"],
    )

    assert draft.message_id is not None
    async with db_session.async_session_factory() as session:
        msg = await MessageRepository(session).get_by_id(draft.message_id)
        assert msg is not None
        cj = msg.content_json or {}
        assert "/media/asset/" in (cj.get("images") or [""])[0]


@pytest.mark.asyncio
async def test_settle_clears_streaming_when_last_is_user(
    tmp_path,
    repo_conv_title: str,
) -> None:
    """streaming:true снимается, если последнее сообщение — user."""
    await dispose_database()
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'stale.sqlite'}"
    safe_configure_database(db_url)
    await init_db()
    assert_not_using_production_database()

    async with db_session.async_session_factory() as session:
        preset_repo = PresetRepository(session)
        preset = await preset_repo.get_default()
        assert preset is not None
        conv_repo = ConversationRepository(session)
        conversation = await conv_repo.create(title=repo_conv_title, preset_id=preset.id)
        msg_repo = MessageRepository(session)
        old = await msg_repo.create(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content_text="старое",
            content_json={"streaming": True, "images": ["/old"]},
        )
        await msg_repo.create(
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content_text="новый вопрос",
        )
        await session.commit()
        conv_id = conversation.id
        old_id = old.id

    async with db_session.async_session_factory() as session:
        msg_repo = MessageRepository(session)
        settled = await msg_repo.settle_stale_streaming_assistant_messages(conv_id)
        await session.commit()
        assert settled == 1
        refreshed = await msg_repo.get_by_id(old_id)
        assert refreshed is not None
        assert refreshed.content_json.get("streaming") is False


@pytest.mark.asyncio
async def test_settle_keeps_streaming_only_on_last_assistant(
    tmp_path,
    repo_conv_title: str,
) -> None:
    """streaming:true остаётся только у последнего assistant в беседе."""
    await dispose_database()
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'two_drafts.sqlite'}"
    safe_configure_database(db_url)
    await init_db()
    assert_not_using_production_database()

    async with db_session.async_session_factory() as session:
        preset_repo = PresetRepository(session)
        preset = await preset_repo.get_default()
        assert preset is not None
        conv_repo = ConversationRepository(session)
        conversation = await conv_repo.create(title=repo_conv_title, preset_id=preset.id)
        msg_repo = MessageRepository(session)
        first = await msg_repo.create(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content_text="первый",
            content_json={"streaming": True},
        )
        second = await msg_repo.create(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content_text="второй",
            content_json={"streaming": True},
        )
        await session.commit()
        conv_id = conversation.id
        first_id = first.id
        second_id = second.id

    async with db_session.async_session_factory() as session:
        msg_repo = MessageRepository(session)
        settled = await msg_repo.settle_stale_streaming_assistant_messages(conv_id)
        await session.commit()
        assert settled == 1
        a = await msg_repo.get_by_id(first_id)
        b = await msg_repo.get_by_id(second_id)
        assert a is not None and b is not None
        assert a.content_json.get("streaming") is False
        assert b.content_json.get("streaming") is True
        streaming = await msg_repo.get_streaming_assistant_message(conv_id)
        assert streaming is not None
        assert streaming.id == second_id


@pytest.mark.asyncio
async def test_settle_clears_last_streaming_when_not_preserved(
    tmp_path,
    repo_conv_title: str,
) -> None:
    """Без активной генерации снять streaming даже с последнего assistant."""
    await dispose_database()
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'orphan.sqlite'}"
    safe_configure_database(db_url)
    await init_db()
    assert_not_using_production_database()

    async with db_session.async_session_factory() as session:
        preset_repo = PresetRepository(session)
        preset = await preset_repo.get_default()
        assert preset is not None
        conv_repo = ConversationRepository(session)
        conversation = await conv_repo.create(title=repo_conv_title, preset_id=preset.id)
        msg_repo = MessageRepository(session)
        draft = await msg_repo.create(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content_text="",
            content_json={"streaming": True, "phase": "text"},
        )
        await session.commit()
        conv_id = conversation.id
        draft_id = draft.id

    async with db_session.async_session_factory() as session:
        msg_repo = MessageRepository(session)
        settled = await msg_repo.settle_stale_streaming_assistant_messages(
            conv_id,
            preserve_last_streaming=False,
        )
        await session.commit()
        assert settled == 1
        refreshed = await msg_repo.get_by_id(draft_id)
        assert refreshed is not None
        assert refreshed.content_json.get("streaming") is False
        assert await msg_repo.get_streaming_assistant_message(conv_id) is None




@pytest.mark.asyncio
async def test_ws_ack_registers_active_turn_identity(monkeypatch) -> None:
    from unittest.mock import AsyncMock

    from app.api import websocket as ws_module

    conversation_id = uuid.uuid4()
    user_message_id = uuid.uuid4()
    send_json = AsyncMock()
    broadcast = AsyncMock()
    monkeypatch.setattr(manager, "send_json", send_json)
    monkeypatch.setattr(ws_module, "broadcast_generation_update", broadcast)
    emit = ws_module._make_turn_emit(conversation_id)
    try:
        await emit("ack", {"user_message_id": str(user_message_id)})
        assert manager.get_active_turn_user_message(conversation_id) == user_message_id
        send_json.assert_awaited_once()
        broadcast.assert_awaited_once_with(conversation_id)
    finally:
        manager.clear_active_task(conversation_id)
