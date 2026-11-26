"""Перегенерация ответа: контекст, инструменты и атомарная замена результата."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from app.config import settings
from app.db.models import MessageRole
from app.db.repositories import (
    AttachmentRepository,
    ConversationRepository,
    MessageRepository,
    PresetRepository,
    PromptMacroRepository,
)
from app.diag_logging import log_event, summarize_llm_messages
from app.integrations.llm_client import LLMCompletion
from app.integrations.sd_recipe import append_live_sd_system_suffix
from app.integrations.tool_definitions import tools_for_preset_slug
from app.services.agent.rag_injector import apply_macros_and_rag_to_system
from app.services.agent.regenerate_builder import build_regenerate_user_message
from app.services.agent.types import AgentTurnResult, EventEmitter
from app.services.message_builder import (
    canonical_stored_image_urls,
    filter_available_image_attachments,
    history_to_llm_messages,
    is_img2img_gen_preset_instruction_block,
    sanitize_llm_messages_for_vision,
)
from app.services.prompt_macro_service import alias_map_from_macros
from app.services.turn_context import TurnContext
from app.services.turn_exceptions import (
    ToolLoopExceeded,
    TurnCancelled,
)
from app.services.turn_realtime import emit_turn_progress
from app.services.user_progress import (
    STAGE_LLM_THINKING,
    STAGE_LLM_TOOLS,
    build_progress,
)

logger = logging.getLogger(__name__)


async def run_regenerate_turn(
    self,
    conversation_id: uuid.UUID,
    user_message_id: uuid.UUID,
    emit: EventEmitter,
    cancel_event: asyncio.Event,
    *,
    llm_model: str | None = None,
    macro_context: str = "selected",
    document_rag: bool = False,
    llm_text_override: str | None = None,
    _session_factory,
    _budget_payload,
) -> AgentTurnResult:
    """Перегенерировать ответ на существующее user-сообщение (без нового user)."""

    async def push_progress(payload: dict[str, Any]) -> None:
        await emit_turn_progress(conversation_id, payload)

    preset_tools: list[dict[str, Any]] | None = None
    llm_messages: list[dict[str, Any]] = []
    rag_hits: list[dict[str, Any]] | None = None

    async with _session_factory() as session:
        conv_repo = ConversationRepository(session)
        preset_repo = PresetRepository(session)
        msg_repo = MessageRepository(session)

        conversation = await conv_repo.get_by_id(conversation_id)
        if conversation is None:
            raise ValueError("Беседа не найдена")

        user_message = await msg_repo.get_by_id(user_message_id)
        if user_message is None or user_message.conversation_id != conversation_id:
            raise ValueError("Сообщение не найдено")
        if user_message.role != MessageRole.USER:
            raise ValueError("Перегенерация возможна только для сообщения пользователя")

        preset = await preset_repo.get_by_id(conversation.preset_id)
        system_prompt = preset.system_prompt if preset else ""
        preset_tools = tools_for_preset_slug(
            preset.slug if preset else None,
            sd_webui_url=self._sd_webui_url,
        )

        user_parts: list[dict[str, Any]] | str
        if user_message.content_json and "parts" in user_message.content_json:
            user_parts = user_message.content_json["parts"]
        else:
            user_parts = user_message.content_text or ""

        await push_progress(build_progress(STAGE_LLM_THINKING))
        stale = await msg_repo.settle_stale_streaming_assistant_messages(
            conversation_id,
        )
        if stale:
            logger.info(
                "Снят streaming с %d зависших черновиков перед перегенерацией",
                stale,
            )

        macro_repo = PromptMacroRepository(session)
        all_macros = await macro_repo.list_all()
        alias_to_body = alias_map_from_macros(all_macros)
        regen_query = user_message.content_text or ""
        if not regen_query.strip() and isinstance(user_parts, list):
            regen_query = " ".join(
                p.get("text", "")
                for p in user_parts
                if isinstance(p, dict) and p.get("type") == "text"
            )
        system_prompt, rag_hits = await apply_macros_and_rag_to_system(
            session,
            conversation_id=conversation_id,
            system_prompt=system_prompt,
            macro_context=macro_context,
            user_text=regen_query,
            all_macros=all_macros,
            document_rag=document_rag,
            log_prefix="(regenerate) ",
        )
        system_prompt = append_live_sd_system_suffix(
            system_prompt,
            self._sd_webui_url,
        )

        history = await msg_repo.list_for_llm(
            conversation_id,
            settings.max_history_messages,
        )
        history = [m for m in history if m.created_at < user_message.created_at]

        att_repo = AttachmentRepository(session)
        user_attachments = await filter_available_image_attachments(
            session,
            await att_repo.list_for_message(user_message_id),
        )

        llm_user_text = (llm_text_override or "").strip() or None
        if llm_user_text:
            hint_head = llm_user_text.split("\n\n", 1)[0].strip()
            has_gen_preset = bool(hint_head and is_img2img_gen_preset_instruction_block(hint_head))
            log_event(
                logger,
                "img2img_gen_preset_turn",
                "regenerate with llm_text override",
                preset_slug=preset.slug if preset else None,
                has_gen_preset_block=has_gen_preset,
                llm_text_len=len(llm_user_text),
                stored_text_len=len(user_message.content_text or ""),
                user_text_preview=llm_user_text[:120],
            )

        if system_prompt:
            llm_messages.append({"role": "system", "content": system_prompt})
        llm_messages.extend(
            history_to_llm_messages(history, alias_to_body=alias_to_body),
        )
        llm_messages.append(
            await build_regenerate_user_message(
                session,
                llm_user_text=llm_user_text,
                user_parts=user_parts,
                user_attachments=user_attachments,
                preset=preset,
                alias_to_body=alias_to_body,
                fallback_text=user_message.content_text or "",
            )
        )

        await session.commit()
        await emit("ack", {"user_message_id": str(user_message.id)})
        logger.info(
            "БД: regenerate ack для user %s; старый ответ сохранён до нового результата",
            user_message.id,
        )

    turn_ctx = TurnContext(
        conversation_id=conversation_id,
        user_message_id=user_message_id,
        emit=emit,
        cancel_event=cancel_event,
        llm_model=llm_model,
        llm_messages=llm_messages,
        is_regenerate=True,
        rag_sources=rag_hits or None,
    )
    stream_draft = turn_ctx.stream_draft
    assert stream_draft is not None

    async def push_tool_images(
        urls: list[str],
        asset_ids: list[str] | None = None,
    ) -> None:
        if not urls:
            return
        await stream_draft.add_images(urls, asset_ids)
        for url in canonical_stored_image_urls(urls, asset_ids):
            await emit("image", {"urls": [url]})

    completion: LLMCompletion | None = None

    for round_idx in range(settings.max_tool_rounds):
        if cancel_event.is_set():
            raise TurnCancelled("Генерация отменена")

        if round_idx > 0:
            await push_progress(build_progress(STAGE_LLM_THINKING))

        async def _on_delta(chunk: str) -> None:
            await stream_draft.on_delta(chunk)

        async def _on_reasoning(chunk: str) -> None:
            await stream_draft.on_reasoning_delta(chunk)

        log_event(
            logger,
            "llm_request",
            "LLM complete_with_stream (regenerate)",
            turn="regenerate",
            round=round_idx + 1,
            model=llm_model or "",
            **summarize_llm_messages(llm_messages),
        )
        async with _session_factory() as session:
            llm_payload = await sanitize_llm_messages_for_vision(
                session,
                llm_messages,
            )
            await session.commit()
        llm_payload = _budget_payload(
            llm_payload,
            model=llm_model,
            turn="regenerate",
        )
        completion = await self._llm.complete_with_stream(
            llm_payload,
            on_text_delta=_on_delta,
            on_reasoning_delta=_on_reasoning,
            cancel_event=cancel_event,
            tools=preset_tools,
            model=llm_model,
        )

        if cancel_event.is_set():
            raise TurnCancelled("Генерация отменена")

        if completion.tool_calls:
            await push_progress(build_progress(STAGE_LLM_TOOLS))
            first_tool = completion.tool_calls[0]["function"]["name"]
            await stream_draft.enter_tool_round(active_tool=first_tool)
            turn_ctx.llm_messages.append(
                {
                    "role": "assistant",
                    "content": completion.content,
                    "tool_calls": completion.tool_calls,
                }
            )
            turn_ctx.tool_calls_meta.extend(completion.tool_calls)

            turn_executor = self._executor(
                None,
                conversation_id,
                cancel_event=cancel_event,
                emit_progress_cb=push_progress,
                emit_image_cb=push_tool_images,
                emit=turn_ctx.emit,
                tool_state=turn_ctx.tool_state,
                allowed_tool_names=tuple(t["function"]["name"] for t in preset_tools),
            )
            anti_loop_done = await self._run_completion_tool_calls(
                ctx=turn_ctx,
                completion=completion,
                turn_executor=turn_executor,
                round_idx=round_idx,
            )
            if anti_loop_done is not None:
                return anti_loop_done

            logger.info("Раунд tools %d/%d", round_idx + 1, settings.max_tool_rounds)
            continue

        await stream_draft.flush_final()
        async with _session_factory() as session:
            msg_repo = MessageRepository(session)
            conv_repo = ConversationRepository(session)
            conversation = await conv_repo.get_by_id(conversation_id)
            user_message = await msg_repo.get_by_id(user_message_id)
            if conversation is None or user_message is None:
                raise ValueError("Беседа или user-сообщение не найдены")
            await msg_repo.delete_after(
                conversation_id,
                after_created_at=user_message.created_at,
            )
            assistant_message = await self._persist_assistant_message(
                msg_repo=msg_repo,
                conv_repo=conv_repo,
                conversation=conversation,
                content_from_llm=self._merge_streamed_llm_text(
                    stream_draft.text,
                    completion.content,
                ),
                all_image_urls=turn_ctx.all_image_urls,
                all_image_asset_ids=turn_ctx.all_image_asset_ids,
                media_url_rewrites=turn_ctx.media_url_rewrites,
                tool_calls_meta=turn_ctx.tool_calls_meta,
                existing_message_id=stream_draft.message_id,
                rag_sources=turn_ctx.rag_sources,
                web_sources=turn_ctx.web_sources,
                reasoning=self._turn_reasoning(stream_draft, completion),
                overflow_note=turn_ctx.tool_state.image_budget_note(),
            )
            await self._emit_turn_done(
                session,
                conversation_id,
                assistant_message,
                emit,
                llm_model=llm_model,
            )
        return AgentTurnResult(
            assistant_text=assistant_message.content_text or "",
            image_urls=turn_ctx.all_image_urls,
            user_message=user_message,
            assistant_message=assistant_message,
        )

    assert completion is not None
    async with _session_factory() as session:
        msg_repo = MessageRepository(session)
        conv_repo = ConversationRepository(session)
        conversation = await conv_repo.get_by_id(conversation_id)
        user_message = await msg_repo.get_by_id(user_message_id)
        if conversation is None or user_message is None:
            raise ValueError("Беседа или user-сообщение не найдены")
        await msg_repo.delete_after(
            conversation_id,
            after_created_at=user_message.created_at,
        )
        partial = await self._complete_after_tool_limit(
            session,
            msg_repo=msg_repo,
            conv_repo=conv_repo,
            conversation=conversation,
            user_message=user_message,
            content_from_llm=None,
            all_image_urls=turn_ctx.all_image_urls,
            all_image_asset_ids=turn_ctx.all_image_asset_ids,
            media_url_rewrites=turn_ctx.media_url_rewrites,
            tool_calls_meta=turn_ctx.tool_calls_meta,
            emit=emit,
            llm_model=llm_model,
            existing_message_id=stream_draft.message_id,
            overflow_note="\n\n".join(
                note
                for note in (
                    self._tool_loop_overflow_note(),
                    turn_ctx.tool_state.image_budget_note(),
                )
                if note
            ),
            rag_sources=turn_ctx.rag_sources,
            web_sources=turn_ctx.web_sources,
            reasoning=self._turn_reasoning(stream_draft, completion),
        )
    if partial is not None:
        return partial
    raise ToolLoopExceeded(f"Превышен лимит вызовов инструментов ({settings.max_tool_rounds})")
