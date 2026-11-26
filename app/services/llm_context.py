"""
Сборка контекста беседы для LLM (история из SQLite, переживает перезапуск сервера).
"""

from __future__ import annotations

import logging
import math
import time
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.repositories import (
    ConversationRepository,
    MessageRepository,
    PresetRepository,
    PromptMacroRepository,
)
from app.integrations.sd_recipe import append_live_sd_system_suffix
from app.integrations.tool_definitions import tools_for_preset_slug
from app.services.macro_search_service import apply_macro_context_to_system
from app.services.message_builder import (
    history_to_llm_messages,
    sanitize_llm_messages_for_vision,
)
from app.services.prompt_macro_service import (
    alias_map_from_macros,
    parse_macro_context_mode,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ContextBudgetResult:
    messages: list[dict[str, Any]]
    estimated_tokens: int
    token_budget: int
    truncated: bool
    groups_dropped: int
    tokenizer: str
    mandatory_over_budget: bool = False


def _flatten_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return " ".join(
            f"{_flatten_text(key)} {_flatten_text(item)}"
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple)):
        return " ".join(_flatten_text(item) for item in value)
    if value is None:
        return ""
    return str(value)


def _token_counter(model: str | None):
    try:
        import tiktoken

        try:
            encoding = tiktoken.encoding_for_model(model or settings.llm_model)
        except (KeyError, ValueError):
            # A local alias can use a tokenizer that tiktoken does not know.
            # Avoid silently treating it as a different model family.
            return lambda text: math.ceil(len(text) / 3.3), "char_fallback_3.3"
        return lambda text: len(encoding.encode(text)), "tiktoken"
    except ImportError:
        return lambda text: math.ceil(len(text) / 3.3), "char_fallback_3.3"


def _message_token_estimate(
    message: dict[str, Any],
    count_text,
) -> int:
    content = message.get("content")
    image_count = 0

    def count_images(value: Any) -> None:
        nonlocal image_count
        if isinstance(value, dict):
            if value.get("type") == "image_url":
                image_count += 1
            for child in value.values():
                count_images(child)
        elif isinstance(value, list):
            for child in value:
                count_images(child)

    count_images(content)
    serialized = _flatten_text(message)
    return 8 + count_text(serialized) + image_count * 4096


def _atomic_message_groups(
    messages: list[dict[str, Any]],
    pinned: set[int],
) -> tuple[list[list[int]], set[int]]:
    groups: list[list[int]] = []
    incomplete: set[int] = set()
    index = 0
    while index < len(messages):
        if index in pinned:
            index += 1
            continue
        message = messages[index]
        calls = message.get("tool_calls") if message.get("role") == "assistant" else None
        if isinstance(calls, list) and calls:
            call_ids = {
                str(call.get("id"))
                for call in calls
                if isinstance(call, dict) and call.get("id")
            }
            group = [index]
            matched: set[str] = set()
            cursor = index + 1
            while cursor < len(messages) and messages[cursor].get("role") == "tool":
                tool_call_id = str(messages[cursor].get("tool_call_id") or "")
                if call_ids and tool_call_id not in call_ids:
                    break
                group.append(cursor)
                if tool_call_id:
                    matched.add(tool_call_id)
                cursor += 1
            if call_ids and matched != call_ids:
                # Incomplete protocol exchange is never sent to the next LLM request.
                incomplete.update(group)
                index = max(cursor, index + 1)
                continue
            groups.append(group)
            index = cursor
            continue
        groups.append([index])
        index += 1
    return groups, incomplete


def budget_llm_messages(
    messages: list[dict[str, Any]],
    *,
    token_budget: int | None = None,
    model: str | None = None,
) -> ContextBudgetResult:
    """Prune oldest complete history groups while pinning system and latest user."""
    budget = max(1, int(token_budget or settings.llm_context_token_budget))
    count_text, tokenizer = _token_counter(model)
    pinned = {
        index for index, message in enumerate(messages)
        if message.get("role") == "system"
    }
    users = [
        index for index, message in enumerate(messages)
        if message.get("role") == "user"
    ]
    if users:
        pinned.add(users[-1])

    groups, incomplete = _atomic_message_groups(messages, pinned)
    kept = [index for index in range(len(messages)) if index not in incomplete]
    dropped = 1 if incomplete else 0

    def estimate(indices: list[int]) -> int:
        return sum(_message_token_estimate(messages[index], count_text) for index in indices)

    current_estimate = estimate(kept)
    for group in groups:
        if current_estimate <= budget:
            break
        for index in group:
            if index in kept:
                kept.remove(index)
        dropped += 1
        current_estimate = estimate(kept)

    mandatory_over = current_estimate > budget
    return ContextBudgetResult(
        messages=[messages[index] for index in kept],
        estimated_tokens=current_estimate,
        token_budget=budget,
        truncated=dropped > 0,
        groups_dropped=dropped,
        tokenizer=tokenizer,
        mandatory_over_budget=mandatory_over,
    )


async def build_conversation_llm_context(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    *,
    macro_context: str | None = None,
    max_messages: int | None = None,
    semantic_query: str | None = None,
    sd_webui_url: str | None = None,
) -> dict[str, Any]:
    """
    Восстановить контекст, который уйдёт в LLM при следующем ходе.

    История читается из БД (не из памяти процесса) — после рестарта сервера
    контекст собирается заново из сохранённых сообщений.
    """
    conv_repo = ConversationRepository(session)
    preset_repo = PresetRepository(session)
    msg_repo = MessageRepository(session)
    macro_repo = PromptMacroRepository(session)

    conversation = await conv_repo.get_by_id(conversation_id)
    if conversation is None:
        raise ValueError("Беседа не найдена")

    await msg_repo.settle_stale_streaming_assistant_messages(conversation_id)

    preset = await preset_repo.get_by_id(conversation.preset_id)
    system_prompt = preset.system_prompt if preset else ""
    mode = parse_macro_context_mode(macro_context)

    all_macros = await macro_repo.list_all()
    alias_to_body = alias_map_from_macros(all_macros)
    system_prompt = await apply_macro_context_to_system(
        session,
        system_prompt,
        mode,
        user_text=semantic_query or "",
        all_macros=all_macros,
    )
    system_prompt = append_live_sd_system_suffix(system_prompt, sd_webui_url)

    cap = max_messages or settings.max_history_messages
    t0 = time.perf_counter()
    history = await msg_repo.list_for_llm(conversation_id, cap)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    if elapsed_ms > 300:
        logger.warning(
            "Сборка истории LLM заняла %.0f ms (conversation=%s, messages=%d, cap=%d). "
            "При лагах уменьшите MAX_HISTORY_MESSAGES.",
            elapsed_ms,
            conversation_id,
            len(history),
            cap,
        )

    llm_messages: list[dict[str, Any]] = []
    if system_prompt:
        llm_messages.append({"role": "system", "content": system_prompt})
    llm_messages.extend(history_to_llm_messages(history, alias_to_body=alias_to_body))
    llm_messages = await sanitize_llm_messages_for_vision(session, llm_messages)
    budgeted = budget_llm_messages(llm_messages, model=settings.llm_model)
    llm_messages = budgeted.messages

    return {
        "conversation_id": str(conversation_id),
        "preset_slug": preset.slug if preset else None,
        "macro_context": mode,
        "max_history_messages": cap,
        "messages_in_context": len(history),
        "truncated": len(history) >= cap or budgeted.truncated,
        "context_tokens_estimated": budgeted.estimated_tokens,
        "context_token_budget": budgeted.token_budget,
        "context_groups_dropped": budgeted.groups_dropped,
        "context_tokenizer": budgeted.tokenizer,
        "context_mandatory_over_budget": budgeted.mandatory_over_budget,
        "tools_available": bool(
            tools_for_preset_slug(
                preset.slug if preset else None,
                sd_webui_url=sd_webui_url,
            )
        ),
        "messages": llm_messages,
    }
