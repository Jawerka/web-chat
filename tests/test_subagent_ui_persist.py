"""T010: снимок content_json.subagents переживает done+finalize."""

from __future__ import annotations

import uuid

import pytest

from app.db import session as db_session
from app.db.models import MessageRole, SubagentRunStatus
from app.db.repositories import (
    ConversationRepository,
    MessageRepository,
    SubagentRunRepository,
)
from app.services.agent.message_persister import persist_assistant_message
from app.services.streaming_draft import AssistantStreamDraft
from tests.helpers import api_create_conversation


async def _noop_emit(_event_type: str, _payload: dict) -> None:
    return None


async def _create_user_message(conv_id: uuid.UUID, text: str = "Please delegate"):
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text=text,
        )
        await session.commit()
        return user_msg.id


async def _create_run(
    conv_id: uuid.UUID,
    user_id: uuid.UUID,
    *,
    status: str,
    role: str = "image",
    depth: int = 1,
    summary: str | None = "Сгенерировано 1 изображение.",
    task: str = "draw sunset",
) -> uuid.UUID:
    async with db_session.async_session_factory() as session:
        run_repo = SubagentRunRepository(session)
        run = await run_repo.create(
            conversation_id=conv_id,
            source_user_message_id=user_id,
            depth=depth,
            role=role,
            task=task,
            status=status,
        )
        await run_repo.update_status(
            run,
            status,
            result_summary=summary,
        )
        await session.commit()
        return run.id


async def _persist_draft(
    conv_id: uuid.UUID,
    user_id: uuid.UUID,
    draft: AssistantStreamDraft,
    *,
    text: str = "Готово.",
):
    snapshot = await draft.take_terminal_subagents_snapshot()
    async with db_session.async_session_factory() as session:
        msg_repo = MessageRepository(session)
        conv_repo = ConversationRepository(session)
        conversation = await conv_repo.get_by_id(conv_id)
        assert conversation is not None
        message = await persist_assistant_message(
            msg_repo=msg_repo,
            conv_repo=conv_repo,
            conversation=conversation,
            content_from_llm=text,
            all_image_urls=[],
            all_image_asset_ids=[],
            media_url_rewrites={},
            tool_calls_meta=[],
            existing_message_id=draft.message_id,
            source_user_message_id=user_id,
            subagents=snapshot,
        )
        await session.commit()
        return message.id


async def _reload_content_json(message_id: uuid.UUID) -> dict:
    async with db_session.async_session_factory() as session:
        msg = await MessageRepository(session).get_by_id(message_id)
        assert msg is not None
        return dict(msg.content_json or {})


@pytest.mark.asyncio
async def test_persist_keeps_terminal_subagents_after_done(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _create_user_message(conv_id)
    run_id = await _create_run(
        conv_id,
        user_id,
        status=SubagentRunStatus.SUCCEEDED.value,
    )

    draft = AssistantStreamDraft(conv_id, _noop_emit)
    await draft.apply_subagent_event(
        "subagent_start",
        {
            "id": str(run_id),
            "role": "image",
            "depth": 1,
            "title": "Генерация изображения",
        },
    )
    await draft.apply_subagent_event(
        "subagent_done",
        {"id": str(run_id), "status": "succeeded", "summary": "Сгенерировано 1 изображение."},
    )
    await draft.enter_tool_round("generate_image")
    after_tool = draft._content_json()
    assert after_tool.get("subagents")
    assert after_tool["subagents"][0]["id"] == str(run_id)
    assert "run_id" not in after_tool["subagents"][0]

    message_id = await _persist_draft(conv_id, user_id, draft)
    stored = await _reload_content_json(message_id)
    items = stored.get("subagents") or []
    assert len(items) == 1
    item = items[0]
    assert item["id"] == str(run_id)
    assert "run_id" not in item
    assert item["role"] == "image"
    assert item["status"] == "succeeded"
    assert stored.get("active_subagents") == []


@pytest.mark.asyncio
async def test_persist_without_runs_omits_or_empties_subagents(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _create_user_message(conv_id, "Just chat, no spawn")

    draft = AssistantStreamDraft(conv_id, _noop_emit)
    await draft.on_delta("Модель пишет, что запустила субагента.")
    message_id = await _persist_draft(conv_id, user_id, draft)
    stored = await _reload_content_json(message_id)
    raw = stored.get("subagents")
    assert raw is None or raw == []
    assert stored.get("active_subagents") == []


@pytest.mark.asyncio
async def test_persist_fake_cache_without_runs_has_no_badge(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _create_user_message(conv_id)
    fake_id = str(uuid.uuid4())

    draft = AssistantStreamDraft(conv_id, _noop_emit)
    await draft.apply_subagent_event(
        "subagent_start",
        {"id": fake_id, "role": "web", "depth": 1, "title": "Загрузка страницы"},
    )
    await draft.apply_subagent_event(
        "subagent_done",
        {"id": fake_id, "status": "succeeded", "summary": "ok"},
    )
    message_id = await _persist_draft(conv_id, user_id, draft)
    stored = await _reload_content_json(message_id)
    raw = stored.get("subagents")
    assert raw is None or raw == []


@pytest.mark.parametrize(
    "status",
    [
        SubagentRunStatus.FAILED.value,
        SubagentRunStatus.CANCELLED.value,
        SubagentRunStatus.REJECTED.value,
    ],
)
@pytest.mark.asyncio
async def test_persist_does_not_store_terminal_as_succeeded(
    client,
    test_conv_title: str,
    status: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _create_user_message(conv_id)
    run_id = await _create_run(
        conv_id,
        user_id,
        status=status,
        summary="worker error",
    )

    draft = AssistantStreamDraft(conv_id, _noop_emit)
    await draft.apply_subagent_event(
        "subagent_start",
        {
            "id": str(run_id),
            "role": "image",
            "depth": 1,
            "title": "Генерация изображения",
        },
    )
    await draft.apply_subagent_event(
        "subagent_done",
        {"id": str(run_id), "status": "succeeded", "summary": "ложь модели"},
    )
    message_id = await _persist_draft(conv_id, user_id, draft)
    stored = await _reload_content_json(message_id)
    items = stored.get("subagents") or []
    assert len(items) == 1
    item = items[0]
    assert item["id"] == str(run_id)
    assert "run_id" not in item
    assert item["status"] == status
    assert item["status"] != "succeeded"
    assert stored.get("active_subagents") == []


@pytest.mark.asyncio
async def test_persist_backfills_when_draft_cache_empty(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    user_id = await _create_user_message(conv_id)
    run_id = await _create_run(
        conv_id,
        user_id,
        status=SubagentRunStatus.SUCCEEDED.value,
        role="document",
        summary="Разобран документ.",
    )
    nested_id = await _create_run(
        conv_id,
        user_id,
        status=SubagentRunStatus.FAILED.value,
        role="web",
        depth=2,
        summary="страница недоступна",
        task="fetch url",
    )

    draft = AssistantStreamDraft(conv_id, _noop_emit)
    await draft.on_delta("Ответ без live-событий.")
    message_id = await _persist_draft(conv_id, user_id, draft)
    stored = await _reload_content_json(message_id)
    items = stored.get("subagents") or []
    by_id = {str(x.get("id")): x for x in items}
    assert str(run_id) in by_id
    assert str(nested_id) in by_id
    assert by_id[str(run_id)]["status"] == "succeeded"
    assert by_id[str(nested_id)]["status"] == "failed"
    assert by_id[str(nested_id)]["depth"] == 2
    assert "run_id" not in by_id[str(run_id)]
    assert stored.get("active_subagents") == []
