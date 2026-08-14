"""Сборка llm_messages для хода беседы."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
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
from app.diag_logging import log_event
from app.integrations.sd_recipe import append_live_sd_system_suffix
from app.services.agent.llm_user_parts import llm_user_parts
from app.services.agent.rag_injector import apply_macros_and_rag_to_system
from app.services.agent.subagent.prompts import append_coordinator_delegation
from app.services.attachment_service import AttachmentService
from app.services.message_builder import (
    append_img2img_batch_hint,
    append_img2img_init_hints,
    build_user_content,
    filter_available_image_attachments,
    format_wd14_tag_block,
    history_to_llm_messages,
    is_img2img_gen_preset_instruction_block,
    strip_img2img_gen_preset_prefix,
)
from app.services.prompt_macro_service import alias_map_from_macros, expand_parts_for_llm
from app.services.wd14_tag_service import tag_user_attachments

logger = logging.getLogger(__name__)


@dataclass
class ConversationTurnPrepareResult:
    """Результат подготовки user-сообщения и llm_messages."""

    user_message_id: uuid.UUID
    llm_messages: list[dict[str, Any]]
    rag_hits: list[dict[str, Any]] | None
    preset_tools: list[dict[str, Any]] | None


async def prepare_conversation_turn(
    session: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    user_text: str,
    attachment_ids: list[uuid.UUID],
    display_text: str | None,
    macro_context: str,
    document_rag: bool,
    wd_tagger: bool,
    tools_for_preset_slug: Any,
    sd_webui_url: str | None = None,
) -> ConversationTurnPrepareResult:
    """Создать user-сообщение и собрать llm_messages для LLM."""
    conv_repo = ConversationRepository(session)
    preset_repo = PresetRepository(session)
    msg_repo = MessageRepository(session)
    att_repo = AttachmentRepository(session)

    conversation = await conv_repo.get_by_id(conversation_id)
    if conversation is None:
        raise ValueError("Беседа не найдена")

    preset = await preset_repo.get_by_id(conversation.preset_id)
    system_prompt = preset.system_prompt if preset else ""
    resolved_tools = tools_for_preset_slug(
        preset.slug if preset else None,
        sd_webui_url=sd_webui_url,
    )

    att_service = AttachmentService(session)
    attachments = await filter_available_image_attachments(
        session,
        await att_service.prepare_for_llm(attachment_ids),
    )

    wd14_entries = []
    if wd_tagger and settings.wd_tagger_enabled and attachments:
        wd14_entries = await tag_user_attachments(session, attachments)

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
    system_prompt = append_live_sd_system_suffix(system_prompt, sd_webui_url)
    system_prompt = append_coordinator_delegation(system_prompt)

    history = await msg_repo.list_for_llm(
        conversation_id,
        settings.max_history_messages,
    )
    history = [m for m in history if m.id != user_message.id]

    llm_messages: list[dict[str, Any]] = []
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

    logger.info(
        "БД: commit user-сообщения %s перед LLM/tools",
        user_message.id,
    )

    return ConversationTurnPrepareResult(
        user_message_id=user_message.id,
        llm_messages=llm_messages,
        rag_hits=rag_hits,
        preset_tools=resolved_tools,
    )


async def prepare_regenerate_turn_messages(
    session: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    user_message_id: uuid.UUID,
    macro_context: str,
    document_rag: bool,
    llm_text_override: str | None,
    tools_for_preset_slug: Any,
    build_regenerate_user_message: Any,
    sd_webui_url: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]] | None, list[dict[str, Any]] | None, Message]:
    """Подготовить llm_messages для regenerate."""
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
        sd_webui_url=sd_webui_url,
    )

    user_parts: list[dict[str, Any]] | str
    if user_message.content_json and "parts" in user_message.content_json:
        user_parts = user_message.content_json["parts"]
    else:
        user_parts = user_message.content_text or ""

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
    system_prompt = append_live_sd_system_suffix(system_prompt, sd_webui_url)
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

    llm_messages: list[dict[str, Any]] = []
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

    return llm_messages, rag_hits, preset_tools, user_message
