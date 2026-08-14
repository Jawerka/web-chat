"""
Оркестратор диалога с LLM и инструментами.

Цикл: запрос к LLM → tool_calls → выполнение → повтор.
Поддержка WebSocket-событий и сохранения в БД.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import Message, MessageRole
from app.db.repositories import (
    AttachmentRepository,
    ConversationRepository,
    MessageRepository,
    PresetRepository,
    PromptMacroRepository,
)
from app.diag_logging import log_event, summarize_llm_messages
from app.integrations.llm_client import LLMClient, LLMCompletion
from app.integrations.sd_recipe import append_live_sd_system_suffix
from app.integrations.tool_definitions import tools_for_preset_slug
from app.integrations.tool_executor import ToolExecutor, ToolResult
from app.services.agent import message_persister as mp
from app.services.agent import tool_call_handler as tch
from app.services.agent.llm_user_parts import llm_user_parts
from app.services.agent.rag_injector import apply_macros_and_rag_to_system
from app.services.agent.regenerate_builder import build_regenerate_user_message
from app.services.agent.subagent.limits import make_subagent_slot
from app.services.agent.subagent.prompts import append_coordinator_delegation
from app.services.agent.tool_call_handler import _SD_TOOL_SEMAPHORE
from app.services.agent.types import AgentTurnResult, EventEmitter
from app.services.attachment_service import AttachmentService
from app.services.message_builder import (
    append_img2img_batch_hint,
    append_img2img_init_hints,
    build_user_content,
    canonical_stored_image_urls,
    filter_available_image_attachments,
    finalize_assistant_text,
    format_wd14_tag_block,
    history_to_llm_messages,
    is_img2img_gen_preset_instruction_block,
    sanitize_llm_messages_for_vision,
    strip_img2img_gen_preset_prefix,
)
from app.services.prompt_macro_service import alias_map_from_macros, expand_parts_for_llm
from app.services.turn_context import TurnContext
from app.services.turn_db import open_turn_session
from app.services.turn_exceptions import (
    ToolLoopExceeded,
    TurnCancelled,
)
from app.services.turn_realtime import emit_turn_progress
from app.services.user_progress import (
    STAGE_LLM_THINKING,
    STAGE_LLM_TOOLS,
    STAGE_WD_TAGGER,
    build_progress,
    is_sd_tool,
)

logger = logging.getLogger(__name__)


def _tag_user_attachments(session, attachments):  # noqa: ANN001
    """Обёртка для monkeypatch в tests (app.services.agent_orchestrator.tag_user_attachments)."""
    from app.services import agent_orchestrator as agent_module

    return agent_module.tag_user_attachments(session, attachments)


class AgentOrchestrator:
    """Оркестрация LLM + tools."""

    def __init__(
        self,
        llm: LLMClient | None = None,
        tool_executor: ToolExecutor | None = None,
        *,
        sd_webui_url: str | None = None,
    ) -> None:
        self._llm = llm or LLMClient()
        self._tools = tool_executor
        self._sd_webui_url = sd_webui_url

    def _executor(
        self,
        session: AsyncSession | None,
        conversation_id: uuid.UUID,
        *,
        source_user_message_id: uuid.UUID | None = None,
        cancel_event: asyncio.Event | None = None,
        emit_progress_cb: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
        emit_image_cb: Callable[[list[str], list[str] | None], Awaitable[None]]
        | None = None,
        emit: EventEmitter | None = None,
        tool_state: Any | None = None,
        subagent_slot: asyncio.Semaphore | None = None,
        subagent_depth: int = 0,
        subagent_run_id: uuid.UUID | None = None,
    ) -> ToolExecutor:
        if self._tools is not None:
            return self._tools
        return ToolExecutor(
            session,
            conversation_id=conversation_id,
            sd_webui_url=self._sd_webui_url,
            source_user_message_id=source_user_message_id,
            cancel_event=cancel_event,
            emit_progress=emit_progress_cb,
            emit_image=emit_image_cb,
            emit=emit,
            tool_state=tool_state,
            subagent_slot=subagent_slot,
            subagent_depth=subagent_depth,
            subagent_run_id=subagent_run_id,
            llm=self._llm,
        )

    @staticmethod
    def _collect_tool_images(
        result: ToolResult,
        all_image_urls: list[str],
        all_image_asset_ids: list[str],
        media_url_rewrites: dict[str, str],
    ) -> None:
        tch.collect_tool_images(
            result, all_image_urls, all_image_asset_ids, media_url_rewrites,
        )

    @staticmethod
    def _merge_streamed_llm_text(
        streamed: str,
        completion_content: str | None,
    ) -> str | None:
        return mp.merge_streamed_llm_text(streamed, completion_content)

    @staticmethod
    def _finalize_assistant_text(
        completion_content: str | None,
        media_url_rewrites: dict[str, str],
    ) -> str:
        return mp.finalize_assistant_body(completion_content, media_url_rewrites)

    @staticmethod
    def _tool_loop_overflow_note() -> str:
        return mp.tool_loop_overflow_note()

    @staticmethod
    def _turn_reasoning(stream_draft, completion: LLMCompletion) -> str | None:
        return mp.turn_reasoning(stream_draft, completion)

    async def _persist_assistant_message(self, **kwargs: Any) -> Message:
        return await mp.persist_assistant_message(**kwargs)

    async def _emit_turn_done(
        self,
        session: AsyncSession,
        conversation_id: uuid.UUID,
        assistant_message: Message,
        emit: EventEmitter,
        *,
        llm_model: str | None = None,
    ) -> None:
        await mp.emit_turn_done(
            session,
            conversation_id,
            assistant_message,
            emit,
            llm_client=self._llm,
            llm_model=llm_model,
        )

    async def _complete_turn_after_anti_loop(
        self,
        *,
        ctx: TurnContext,
        reasoning: str | None,
        overflow_note: str | None = None,
    ) -> AgentTurnResult | None:
        return await tch.complete_turn_after_anti_loop(
            ctx=ctx,
            llm_client=self._llm,
            reasoning=reasoning,
            overflow_note=overflow_note,
        )

    async def _complete_after_tool_limit(
        self,
        session: AsyncSession,
        **kwargs: Any,
    ) -> AgentTurnResult | None:
        existing = kwargs.pop("existing_message", None)
        if existing is not None and "existing_message_id" not in kwargs:
            kwargs["existing_message_id"] = existing.id
        return await mp.complete_after_tool_limit(
            session,
            llm_client=self._llm,
            **kwargs,
        )

    async def _run_completion_tool_calls(
        self,
        *,
        ctx: TurnContext,
        completion: LLMCompletion,
        turn_executor: ToolExecutor,
        round_idx: int,
    ) -> AgentTurnResult | None:
        return await tch.run_completion_tool_calls(
            ctx=ctx,
            completion=completion,
            turn_executor=turn_executor,
            round_idx=round_idx,
            llm_client=self._llm,
            complete_after_anti_loop=self._complete_turn_after_anti_loop,
        )

    @staticmethod
    def _llm_user_parts(parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return llm_user_parts(parts)

    async def run_conversation_turn(
        self,
        conversation_id: uuid.UUID,
        user_text: str,
        attachment_ids: list[uuid.UUID],
        emit: EventEmitter,
        cancel_event: asyncio.Event,
        *,
        display_text: str | None = None,
        llm_model: str | None = None,
        macro_context: str = "selected",
        document_rag: bool = False,
        wd_tagger: bool = True,
    ) -> AgentTurnResult:
        """
        Полный ход в беседе: сохранение user/assistant, стриминг WS-событий.

        Сессия БД открывается только на короткие операции (P3.1), не на время LLM/SD.

        Raises:
            ValueError: Беседа не найдена.
            ToolLoopExceeded: Слишком много раундов tools.
            TurnCancelled: Отмена через cancel_event.
            LLMError: Ошибка LLM.
        """
        async def push_progress(payload: dict[str, Any]) -> None:
            await emit_turn_progress(conversation_id, payload)

        preset_tools: list[dict[str, Any]] | None = None
        llm_messages: list[dict[str, Any]] = []
        rag_hits: list[dict[str, Any]] | None = None
        user_message_id: uuid.UUID

        async with open_turn_session() as session:
            conv_repo = ConversationRepository(session)
            preset_repo = PresetRepository(session)
            msg_repo = MessageRepository(session)
            att_repo = AttachmentRepository(session)

            conversation = await conv_repo.get_by_id(conversation_id)
            if conversation is None:
                raise ValueError("Беседа не найдена")

            preset = await preset_repo.get_by_id(conversation.preset_id)
            system_prompt = preset.system_prompt if preset else ""
            preset_tools = tools_for_preset_slug(
                preset.slug if preset else None,
                sd_webui_url=self._sd_webui_url,
            )

            att_service = AttachmentService(session)
            attachments = await filter_available_image_attachments(
                session,
                await att_service.prepare_for_llm(attachment_ids),
            )

            wd14_entries = []
            if wd_tagger and settings.wd_tagger_enabled and attachments:
                await push_progress(build_progress(STAGE_WD_TAGGER))
                wd14_entries = await _tag_user_attachments(session, attachments)

            stored_text = (
                display_text
                if display_text is not None
                else strip_img2img_gen_preset_prefix(user_text)
            )
            hint_head = user_text.split("\n\n", 1)[0].strip() if user_text else ""
            has_gen_preset = bool(
                hint_head and is_img2img_gen_preset_instruction_block(hint_head)
            )
            log_event(
                logger,
                "img2img_gen_preset_turn",
                "user turn text split",
                preset_slug=preset.slug if preset else None,
                has_gen_preset_block=has_gen_preset,
                llm_text_len=len(user_text),
                stored_text_len=len(stored_text),
                display_text_provided=display_text is not None,
                user_text_preview=user_text[:120] if user_text else "",
                stored_text_preview=stored_text[:120] if stored_text else "",
            )
            llm_text_for_build = user_text
            if wd14_entries:
                tag_block = format_wd14_tag_block(wd14_entries)
                if tag_block:
                    llm_text_for_build = f"{tag_block}\n\n{user_text}" if user_text else tag_block
            stored_parts = build_user_content(stored_text, attachments)
            llm_parts = build_user_content(llm_text_for_build, attachments)
            if preset and preset.slug == "img2img":
                llm_parts = append_img2img_init_hints(
                    llm_parts,
                    attachments,
                    image_parts=llm_parts,
                )
                llm_parts = append_img2img_batch_hint(llm_parts, llm_text_for_build)
            content_json: dict[str, Any] = {"parts": stored_parts}
            if wd14_entries:
                content_json["wd14"] = [e.to_dict() for e in wd14_entries]
            user_message = await msg_repo.create(
                conversation_id=conversation_id,
                role=MessageRole.USER,
                content_text=stored_text,
                content_json=content_json,
            )
            user_message_id = user_message.id
            if attachment_ids:
                await att_repo.link_to_message(
                    attachment_ids,
                    message_id=user_message.id,
                    conversation_id=conversation_id,
                )
            await conv_repo.update(conversation, clear_composer_draft=True)
            purged = await att_repo.delete_pending_for_conversation(conversation_id)
            if purged:
                logger.info(
                    "Удалено %d неотправленных pending-вложений беседы %s",
                    purged,
                    conversation_id,
                )

            await emit("ack", {"user_message_id": str(user_message.id)})

            await push_progress(build_progress(STAGE_LLM_THINKING))
            stale = await msg_repo.settle_stale_streaming_assistant_messages(
                conversation_id,
            )
            if stale:
                logger.info(
                    "Снят streaming с %d зависших черновиков перед новым ходом",
                    stale,
                )

            macro_repo = PromptMacroRepository(session)
            all_macros = await macro_repo.list_all()
            alias_to_body = alias_map_from_macros(all_macros)
            system_prompt, rag_hits = await apply_macros_and_rag_to_system(
                session,
                conversation_id=conversation_id,
                system_prompt=system_prompt,
                macro_context=macro_context,
                user_text=stored_text or user_text,
                all_macros=all_macros,
                document_rag=document_rag,
            )
            system_prompt = append_live_sd_system_suffix(
                system_prompt,
                self._sd_webui_url,
            )
            system_prompt = append_coordinator_delegation(system_prompt)

            history = await msg_repo.list_for_llm(
                conversation_id,
                settings.max_history_messages,
            )
            history = [m for m in history if m.id != user_message.id]

            if system_prompt:
                llm_messages.append({"role": "system", "content": system_prompt})
            llm_messages.extend(
                history_to_llm_messages(history, alias_to_body=alias_to_body),
            )
            llm_messages.append(
                {
                    "role": "user",
                    "content": llm_user_parts(
                        expand_parts_for_llm(llm_parts, alias_to_body),
                    ),
                }
            )

            await session.commit()
            logger.info(
                "БД: commit user-сообщения %s перед LLM/tools",
                user_message.id,
            )

        turn_ctx = TurnContext(
            conversation_id=conversation_id,
            user_message_id=user_message_id,
            emit=emit,
            cancel_event=cancel_event,
            llm_model=llm_model,
            llm_messages=llm_messages,
            rag_sources=rag_hits or None,
            subagent_depth=0,
            subagent_slot=make_subagent_slot(),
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
                "LLM complete_with_stream",
                turn="conversation",
                round=round_idx + 1,
                model=llm_model or "",
                **summarize_llm_messages(llm_messages),
            )
            async with open_turn_session() as session:
                llm_payload = await sanitize_llm_messages_for_vision(
                    session,
                    llm_messages,
                )
                await session.commit()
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
                    source_user_message_id=user_message_id,
                    cancel_event=cancel_event,
                    emit_progress_cb=push_progress,
                    emit_image_cb=push_tool_images,
                    emit=turn_ctx.emit,
                    tool_state=turn_ctx.tool_state,
                    subagent_slot=turn_ctx.subagent_slot,
                    subagent_depth=turn_ctx.subagent_depth,
                    subagent_run_id=turn_ctx.subagent_run_id,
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

            await stream_draft.flush()
            async with open_turn_session() as session:
                msg_repo = MessageRepository(session)
                conv_repo = ConversationRepository(session)
                conversation = await conv_repo.get_by_id(conversation_id)
                user_message = await msg_repo.get_by_id(user_message_id)
                if conversation is None or user_message is None:
                    raise ValueError("Беседа или user-сообщение не найдены")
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
                    source_user_message_id=user_message.id,
                    subagents=await stream_draft.take_terminal_subagents_snapshot(),
                )
                await self._emit_turn_done(
                    session,
                    conversation_id,
                    assistant_message,
                    emit,
                    llm_model=llm_model,
                )
                await session.commit()
            return AgentTurnResult(
                assistant_text=assistant_message.content_text or "",
                image_urls=turn_ctx.all_image_urls,
                user_message=user_message,
                assistant_message=assistant_message,
            )

        assert completion is not None
        async with open_turn_session() as session:
            msg_repo = MessageRepository(session)
            conv_repo = ConversationRepository(session)
            conversation = await conv_repo.get_by_id(conversation_id)
            user_message = await msg_repo.get_by_id(user_message_id)
            if conversation is None or user_message is None:
                raise ValueError("Беседа или user-сообщение не найдены")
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
                overflow_note=self._tool_loop_overflow_note(),
                rag_sources=turn_ctx.rag_sources,
                web_sources=turn_ctx.web_sources,
                reasoning=self._turn_reasoning(stream_draft, completion),
                source_user_message_id=user_message.id,
                subagents=await stream_draft.take_terminal_subagents_snapshot(),
            )
            await session.commit()
        if partial is not None:
            return partial
        raise ToolLoopExceeded(f"Превышен лимит вызовов инструментов ({settings.max_tool_rounds})")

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
    ) -> AgentTurnResult:
        """Перегенерировать ответ на существующее user-сообщение (без нового user)."""
        async def push_progress(payload: dict[str, Any]) -> None:
            await emit_turn_progress(conversation_id, payload)

        preset_tools: list[dict[str, Any]] | None = None
        llm_messages: list[dict[str, Any]] = []
        rag_hits: list[dict[str, Any]] | None = None

        async with open_turn_session() as session:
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

            await msg_repo.delete_after(
                conversation_id,
                after_created_at=user_message.created_at,
            )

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

            await emit("ack", {"user_message_id": str(user_message.id)})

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
            system_prompt = append_coordinator_delegation(system_prompt)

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
                has_gen_preset = bool(
                    hint_head and is_img2img_gen_preset_instruction_block(hint_head)
                )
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
            logger.info(
                "БД: commit после delete_after, user %s перед LLM/tools",
                user_message.id,
            )

        turn_ctx = TurnContext(
            conversation_id=conversation_id,
            user_message_id=user_message_id,
            emit=emit,
            cancel_event=cancel_event,
            llm_model=llm_model,
            llm_messages=llm_messages,
            rag_sources=rag_hits or None,
            subagent_depth=0,
            subagent_slot=make_subagent_slot(),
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
            async with open_turn_session() as session:
                llm_payload = await sanitize_llm_messages_for_vision(
                    session,
                    llm_messages,
                )
                await session.commit()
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
                    source_user_message_id=user_message_id,
                    cancel_event=cancel_event,
                    emit_progress_cb=push_progress,
                    emit_image_cb=push_tool_images,
                    emit=turn_ctx.emit,
                    tool_state=turn_ctx.tool_state,
                    subagent_slot=turn_ctx.subagent_slot,
                    subagent_depth=turn_ctx.subagent_depth,
                    subagent_run_id=turn_ctx.subagent_run_id,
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

            await stream_draft.flush()
            async with open_turn_session() as session:
                msg_repo = MessageRepository(session)
                conv_repo = ConversationRepository(session)
                conversation = await conv_repo.get_by_id(conversation_id)
                user_message = await msg_repo.get_by_id(user_message_id)
                if conversation is None or user_message is None:
                    raise ValueError("Беседа или user-сообщение не найдены")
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
                    source_user_message_id=user_message.id,
                    subagents=await stream_draft.take_terminal_subagents_snapshot(),
                )
                await self._emit_turn_done(
                    session,
                    conversation_id,
                    assistant_message,
                    emit,
                    llm_model=llm_model,
                )
                await session.commit()
            return AgentTurnResult(
                assistant_text=assistant_message.content_text or "",
                image_urls=turn_ctx.all_image_urls,
                user_message=user_message,
                assistant_message=assistant_message,
            )

        assert completion is not None
        async with open_turn_session() as session:
            msg_repo = MessageRepository(session)
            conv_repo = ConversationRepository(session)
            conversation = await conv_repo.get_by_id(conversation_id)
            user_message = await msg_repo.get_by_id(user_message_id)
            if conversation is None or user_message is None:
                raise ValueError("Беседа или user-сообщение не найдены")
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
                overflow_note=self._tool_loop_overflow_note(),
                rag_sources=turn_ctx.rag_sources,
                web_sources=turn_ctx.web_sources,
                reasoning=self._turn_reasoning(stream_draft, completion),
                source_user_message_id=user_message.id,
                subagents=await stream_draft.take_terminal_subagents_snapshot(),
            )
            await session.commit()
        if partial is not None:
            return partial
        raise ToolLoopExceeded(f"Превышен лимит вызовов инструментов ({settings.max_tool_rounds})")

    async def run_turn(
        self,
        user_text: str,
        *,
        system_prompt: str | None = None,
        history: list[dict[str, Any]] | None = None,
        emit: EventEmitter | None = None,
    ) -> AgentTurnResult:
        """Упрощённый ход без БД (CLI test_agent)."""
        messages: list[dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_text})

        all_image_urls: list[str] = []
        tools = self._tools or ToolExecutor()

        for _round_idx in range(settings.max_tool_rounds):
            completion = await self._llm.complete(messages)

            if completion.tool_calls:
                messages.append(
                    {
                        "role": "assistant",
                        "content": completion.content,
                        "tool_calls": completion.tool_calls,
                    }
                )
                async def _run_cli_tool(
                    tc: dict[str, Any],
                ) -> tuple[dict[str, Any], str, str, list[str]]:
                    fn = tc["function"]
                    name = fn["name"]
                    args = self._llm.parse_tool_arguments(fn["arguments"])
                    if emit:
                        await emit("tool_start", {"name": name, "arguments": args})
                    try:

                        async def _run() -> ToolResult:
                            return await tools.run(name, args)

                        if is_sd_tool(name):
                            async with _SD_TOOL_SEMAPHORE:
                                result = await _run()
                        else:
                            result = await _run()
                        result_content = result.content
                        result_urls = list(result.image_urls)
                    except Exception as exc:
                        result_content = f"Ошибка инструмента {name}: {exc}"
                        result_urls = []
                    return tc, name, result_content, result_urls

                cli_results = await asyncio.gather(
                    *[_run_cli_tool(tc) for tc in completion.tool_calls],
                )
                for tc, name, result_content, result_urls in cli_results:
                    for url in canonical_stored_image_urls(result_urls, None):
                        if url not in all_image_urls:
                            all_image_urls.append(url)
                        if emit:
                            await emit("image", {"urls": [url]})
                    if emit:
                        await emit("tool_done", {"name": name, "summary": result_content[:200]})
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc["id"],
                            "content": result_content,
                        }
                    )
                continue

            text = finalize_assistant_text(completion.content)
            if emit and text:
                await emit("text_delta", {"content": text})
            if emit:
                await emit("done", {})
            return AgentTurnResult(assistant_text=text, image_urls=all_image_urls)

        if all_image_urls:
            text = finalize_assistant_text(self._tool_loop_overflow_note())
            if emit:
                await emit("text_delta", {"content": text})
                await emit("done", {})
            return AgentTurnResult(assistant_text=text, image_urls=all_image_urls)
        raise ToolLoopExceeded(f"Превышен лимит вызовов инструментов ({settings.max_tool_rounds})")
