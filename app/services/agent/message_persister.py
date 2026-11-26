"""Сохранение assistant-сообщений и завершение хода."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import Conversation, Message, MessageRole
from app.db.repositories import ConversationRepository, MessageRepository
from app.integrations.llm_client import LLMCompletion
from app.services.agent.types import AgentTurnResult, EventEmitter
from app.services.conversation_title_service import maybe_generate_conversation_title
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
    # Lazy: avoid circular import message_builder ↔ agent.orchestrator (cleanup path).
    from app.services.message_builder import finalize_assistant_text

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
) -> Message:
    body = content_from_llm or ""
    if overflow_note:
        body = f"{overflow_note}\n\n{body}".strip() if body else overflow_note
    text = finalize_assistant_body(body, media_url_rewrites)
    reasoning_text = (reasoning or "").strip() or None
    from app.services.message_builder import canonical_stored_image_urls

    stored_images = canonical_stored_image_urls(
        all_image_urls,
        all_image_asset_ids,
    )
    existing_message: Message | None = None
    if existing_message_id is not None:
        existing_message = await msg_repo.get_by_id(existing_message_id)
    payload: dict[str, Any] = {
        "images": stored_images,
        "image_asset_ids": all_image_asset_ids,
        "tool_calls": tool_calls_meta,
        "reasoning": reasoning_text,
    }
    if rag_sources:
        payload["rag_sources"] = rag_sources
    if web_sources:
        payload["web_sources"] = web_sources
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
    """Сначала commit, затем ``done``; автозаголовок — в фоне.

    Автозаголовок ходит в LLM и может занять секунды; нельзя держать
    streaming/busy хода до его завершения (особенно после web_search).
    """
    await session.commit()  # Подтверждение только после durable записи.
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
