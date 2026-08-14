"""Сохранение assistant-сообщений и завершение хода."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import Conversation, Message, MessageRole
from app.db.repositories import ConversationRepository, MessageRepository, SubagentRunRepository
from app.integrations.llm_client import LLMCompletion
from app.services.agent.subagent.snapshot import (
    CONTENT_KEY_ACTIVE_SUBAGENTS,
    CONTENT_KEY_SUBAGENTS,
    TERMINAL_STATUSES,
    reconcile_subagents_snapshot,
)
from app.services.agent.types import AgentTurnResult, EventEmitter
from app.services.conversation_title_service import maybe_generate_conversation_title
from app.services.message_builder import canonical_stored_image_urls, finalize_assistant_text
from app.services.streaming_draft import AssistantStreamDraft
from app.services.turn_db import open_turn_session
from app.services.turn_realtime import turn_realtime
from app.services.turn_status import patch_completed

logger = logging.getLogger(__name__)

def merge_streamed_llm_text(
    streamed: str,
    completion_content: str | None,
) -> str | None:
    """Объединить накопленный стрим черновика с финальным content от LLM."""
    buf = (streamed or "").strip()
    llm = (completion_content or "").strip()
    if buf and llm:
        if buf == llm or llm in buf:
            return buf
        if buf in llm:
            return llm
        if len(buf) > len(llm):
            return buf
        if len(llm) > len(buf):
            return llm
        return f"{buf}\n\n{llm}".strip()
    return buf or llm or None


def finalize_assistant_body(
    completion_content: str | None,
    media_url_rewrites: dict[str, str],
) -> str:
    """Текст ответа без markdown-картинок (изображения — в content_json)."""
    return finalize_assistant_text(
        completion_content,
        media_url_rewrites=media_url_rewrites,
    )


def tool_loop_overflow_note() -> str:
    return (
        f"Достигнут лимит шагов с инструментами ({settings.max_tool_rounds}). "
        "Ниже все изображения, созданные на этом этапе."
    )


def turn_reasoning(
    stream_draft: AssistantStreamDraft,
    completion: LLMCompletion,
) -> str | None:
    text = (stream_draft.reasoning or completion.reasoning or "").strip()
    return text or None


def _copy_subagent_items(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    items: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        cleaned = dict(item)
        cleaned.pop("run_id", None)
        items.append(cleaned)
    return items


def _terminal_subagent_items(raw: Any) -> list[dict[str, Any]]:
    return [
        item
        for item in _copy_subagent_items(raw)
        if str(item.get("status") or "") in TERMINAL_STATUSES
    ]


def _subagents_cache_incomplete(
    cache: list[dict[str, Any]],
    runs: list[Any],
) -> bool:
    if not cache:
        return True
    cache_ids = {str(item.get("id")) for item in cache if item.get("id")}
    run_ids = {str(run.id) for run in runs}
    if cache_ids - run_ids:
        return True
    terminal_ids = {
        str(run.id) for run in runs if str(run.status) in TERMINAL_STATUSES
    }
    if not terminal_ids.issubset(cache_ids):
        return True
    cache_status = {
        str(item.get("id")): str(item.get("status") or "")
        for item in cache
        if item.get("id")
    }
    for run in runs:
        status = str(run.status or "")
        if status not in TERMINAL_STATUSES:
            continue
        if cache_status.get(str(run.id)) != status:
            return True
    return False


async def resolve_subagents_for_persist(
    *,
    msg_repo: MessageRepository,
    conversation_id: uuid.UUID,
    existing_message: Message | None,
    source_user_message_id: uuid.UUID | None,
    subagents: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Снимок черновика + дозапись из учёта, если кэш неполный."""
    cache = _terminal_subagent_items(subagents)
    if not cache and existing_message is not None:
        cache = _terminal_subagent_items(
            (existing_message.content_json or {}).get(CONTENT_KEY_SUBAGENTS),
        )
    if source_user_message_id is None:
        return cache
    run_repo = SubagentRunRepository(msg_repo._session)
    runs = await run_repo.list_by_conversation_and_user_message(
        conversation_id,
        source_user_message_id,
    )
    if not runs or _subagents_cache_incomplete(cache, runs):
        return reconcile_subagents_snapshot(cache, runs)
    return cache


async def persist_assistant_message(
    *,
    msg_repo: MessageRepository,
    conv_repo: ConversationRepository,
    conversation: Conversation,
    content_from_llm: str | None,
    all_image_urls: list[str],
    all_image_asset_ids: list[str],
    media_url_rewrites: dict[str, str],
    tool_calls_meta: list[dict[str, Any]],
    overflow_note: str | None = None,
    existing_message_id: uuid.UUID | None = None,
    rag_sources: list[dict[str, Any]] | None = None,
    web_sources: list[dict[str, Any]] | None = None,
    reasoning: str | None = None,
    source_user_message_id: uuid.UUID | None = None,
    subagents: list[dict[str, Any]] | None = None,
) -> Message:
    body = content_from_llm or ""
    if overflow_note:
        body = f"{overflow_note}\n\n{body}".strip() if body else overflow_note
    text = finalize_assistant_body(body, media_url_rewrites)
    reasoning_text = (reasoning or "").strip() or None
    stored_images = canonical_stored_image_urls(
        all_image_urls,
        all_image_asset_ids,
    )
    existing_message: Message | None = None
    if existing_message_id is not None:
        existing_message = await msg_repo.get_by_id(existing_message_id)
    snapshot = await resolve_subagents_for_persist(
        msg_repo=msg_repo,
        conversation_id=conversation.id,
        existing_message=existing_message,
        source_user_message_id=source_user_message_id,
        subagents=subagents,
    )
    payload: dict[str, Any] = {
        "images": stored_images,
        "image_asset_ids": all_image_asset_ids,
        "tool_calls": tool_calls_meta,
        "reasoning": reasoning_text,
        CONTENT_KEY_ACTIVE_SUBAGENTS: [],
    }
    if rag_sources:
        payload["rag_sources"] = rag_sources
    if web_sources:
        payload["web_sources"] = web_sources
    if snapshot:
        payload[CONTENT_KEY_SUBAGENTS] = snapshot
    content_json = patch_completed(payload)
    if existing_message is not None:
        await msg_repo.update_content(
            existing_message,
            content_text=text,
            content_json=content_json,
        )
        await conv_repo.touch(conversation)
        turn_realtime().clear_streaming_message(conversation.id)
        return existing_message
    message = await msg_repo.create(
        conversation_id=conversation.id,
        role=MessageRole.ASSISTANT,
        content_text=text,
        content_json=content_json,
    )
    await conv_repo.touch(conversation)
    turn_realtime().clear_streaming_message(conversation.id)
    return message


async def emit_turn_done(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    assistant_message: Message,
    emit: EventEmitter,
    *,
    llm_client: Any,
    llm_model: str | None = None,
) -> None:
    """Сначала ``done`` (разблокировка UI); автозаголовок — в фоне.

    Автозаголовок ходит в LLM и может занять секунды; нельзя держать
    streaming/busy хода до его завершения (особенно после web_search).
    """
    del session  # title uses its own session in background
    payload: dict[str, Any] = {
        "assistant_message_id": str(assistant_message.id),
    }
    turn_realtime().clear_progress(conversation_id)
    await emit("done", payload)

    async def _autotitle_bg() -> None:
        try:
            async with open_turn_session() as title_session:
                new_title = await maybe_generate_conversation_title(
                    title_session,
                    conversation_id,
                    llm_client,
                    model=llm_model,
                )
                await title_session.commit()
            if new_title:
                await emit(
                    "conversation_title",
                    {"conversation_title": new_title},
                )
        except Exception:
            logger.exception(
                "autotitle after done failed: conv=%s",
                conversation_id,
            )

    asyncio.create_task(_autotitle_bg())


async def complete_after_tool_limit(
    session: AsyncSession,
    *,
    msg_repo: MessageRepository,
    conv_repo: ConversationRepository,
    conversation: Conversation,
    user_message: Message,
    content_from_llm: str | None,
    all_image_urls: list[str],
    all_image_asset_ids: list[str],
    media_url_rewrites: dict[str, str],
    tool_calls_meta: list[dict[str, Any]],
    emit: EventEmitter,
    llm_client: Any,
    llm_model: str | None = None,
    existing_message_id: uuid.UUID | None = None,
    overflow_note: str | None = None,
    rag_sources: list[dict[str, Any]] | None = None,
    web_sources: list[dict[str, Any]] | None = None,
    reasoning: str | None = None,
    source_user_message_id: uuid.UUID | None = None,
    subagents: list[dict[str, Any]] | None = None,
) -> AgentTurnResult | None:
    """Сохранить частичный ответ, если лимит tools исчерпан, но есть результат."""
    if not all_image_urls and not tool_calls_meta:
        return None
    assistant_message = await persist_assistant_message(
        msg_repo=msg_repo,
        conv_repo=conv_repo,
        conversation=conversation,
        content_from_llm=content_from_llm,
        all_image_urls=all_image_urls,
        all_image_asset_ids=all_image_asset_ids,
        media_url_rewrites=media_url_rewrites,
        tool_calls_meta=tool_calls_meta,
        overflow_note=overflow_note,
        existing_message_id=existing_message_id,
        rag_sources=rag_sources,
        web_sources=web_sources,
        reasoning=reasoning,
        source_user_message_id=source_user_message_id or user_message.id,
        subagents=subagents,
    )
    await emit_turn_done(
        session,
        conversation.id,
        assistant_message,
        emit,
        llm_client=llm_client,
        llm_model=llm_model,
    )
    return AgentTurnResult(
        assistant_text=assistant_message.content_text or "",
        image_urls=all_image_urls,
        user_message=user_message,
        assistant_message=assistant_message,
    )
