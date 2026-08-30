"""Обработка tool calls в ходе агента."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.config import settings
from app.diag_logging import log_event
from app.integrations.llm_client import LLMClient
from app.integrations.tool_executor import ToolExecutor, ToolResult
from app.services.agent import message_persister as mp
from app.services.agent.types import AgentTurnResult
from app.services.img2img_tool_coalesce import COALESCED_TOOL_NOTE, group_tool_call_batches
from app.services.message_builder import canonical_stored_image_urls
from app.services.turn_context import TurnContext
from app.services.turn_db import open_turn_session
from app.services.turn_exceptions import ToolAntiLoopExceeded, TurnCancelled
from app.services.user_progress import is_sd_tool

logger = logging.getLogger(__name__)

# Process-wide: one SD generate at a time. Nested spawn MUST acquire this
# same object (SubagentRunner._execute_worker_tools) — a second Semaphore(1)
# would bypass FR-018 / T027.
_SD_TOOL_SEMAPHORE = asyncio.Semaphore(1)

ANTI_LOOP_SKIP_MSG = "Вызов инструмента пропущен: лимит повторов в этом ходе."
ANTI_LOOP_EARLY_DONE_NOTE = (
    "Генерация завершена: повторные вызовы инструмента остановлены."
)


def collect_tool_images(
    result: ToolResult,
    all_image_urls: list[str],
    all_image_asset_ids: list[str],
    media_url_rewrites: dict[str, str],
) -> None:
    """Добавить URL/asset id из результата инструмента."""
    if result.image_asset_ids:
        for aid in result.image_asset_ids:
            if aid not in all_image_asset_ids:
                all_image_asset_ids.append(aid)
    for url in canonical_stored_image_urls(
        result.image_urls,
        result.image_asset_ids,
    ):
        if url not in all_image_urls:
            all_image_urls.append(url)
    if result.url_rewrites:
        media_url_rewrites.update(result.url_rewrites)


async def execute_single_tool_call(
    *,
    ctx: TurnContext,
    tc: dict[str, Any],
    name: str,
    args: dict[str, Any],
    turn_executor: ToolExecutor,
    round_idx: int,
) -> tuple[dict[str, Any], str, ToolResult]:
    """Один tool_call; SD-tools сериализуются через _SD_TOOL_SEMAPHORE."""
    stream_draft = ctx.stream_draft
    assert stream_draft is not None
    await stream_draft.set_active_tool(name)
    await ctx.emit("tool_start", {"name": name, "arguments": args})
    log_event(
        logger,
        "tool_start",
        f"tool_start {name} round={round_idx + 1}",
        tool=name,
        round=round_idx + 1,
    )
    try:

        async def _run() -> ToolResult:
            return await turn_executor.run(name, args)

        if is_sd_tool(name):
            async with _SD_TOOL_SEMAPHORE:
                result = await _run()
        else:
            result = await _run()
    except TurnCancelled:
        raise
    except Exception as exc:
        logger.exception("Ошибка инструмента %s", name)
        result = ToolResult(
            content=f"Ошибка инструмента {name}: {exc}",
            image_urls=[],
        )
    return tc, name, result


async def apply_tool_result_to_ctx(
    *,
    ctx: TurnContext,
    tc: dict[str, Any],
    name: str,
    result: ToolResult,
) -> None:
    stream_draft = ctx.stream_draft
    assert stream_draft is not None
    result_content = result.content
    if ctx.subagent_depth == 0:
        from app.services.agent.subagent.folding import cap_coordinator_tool_result

        result_content = cap_coordinator_tool_result(result_content)
    collect_tool_images(
        result,
        ctx.all_image_urls,
        ctx.all_image_asset_ids,
        ctx.media_url_rewrites,
    )
    _collect_web_sources_into_ctx(ctx, name=name, content=result.content)
    await stream_draft.add_images(
        result.image_urls,
        result.image_asset_ids,
    )
    if not result.images_streamed:
        for url in canonical_stored_image_urls(
            result.image_urls,
            result.image_asset_ids,
        ):
            await ctx.emit("image", {"urls": [url]})
    summary = _tool_done_summary(name, result.content, result_content)
    await ctx.emit(
        "tool_done",
        {"name": name, "summary": summary[:200]},
    )
    ctx.llm_messages.append(
        {
            "role": "tool",
            "tool_call_id": tc["id"],
            "content": result_content,
        }
    )


def _tool_done_summary(name: str, raw_content: str, capped_content: str) -> str:
    if name != "web_search":
        return capped_content[:200]
    try:
        import json

        payload = json.loads(raw_content or "")
    except (json.JSONDecodeError, TypeError):
        return capped_content[:200]
    if not isinstance(payload, dict):
        return capped_content[:200]
    if payload.get("status") == "rejected":
        err = str(payload.get("error") or "rejected")
        return f"web_search · {err}"[:200]
    query = str(payload.get("query") or "").strip()
    results = payload.get("results") if isinstance(payload.get("results"), list) else []
    n = len(results)
    label = f"{query} · {n} результатов" if query else f"{n} результатов"
    return label[:200]


def _collect_web_sources_into_ctx(
    ctx: TurnContext,
    *,
    name: str,
    content: str,
) -> None:
    import json

    from app.services.agent.subagent.folding import (
        merge_web_sources,
        web_sources_from_fetch_payload,
        web_sources_from_fold_artifacts,
        web_sources_from_search_payload,
    )

    new_items: list[dict[str, Any]] = []
    try:
        payload = json.loads(content or "")
    except (json.JSONDecodeError, TypeError):
        payload = None
    if name == "web_search" and isinstance(payload, dict):
        new_items = web_sources_from_search_payload(payload)
    elif name == "fetch_url" and isinstance(payload, dict):
        new_items = web_sources_from_fetch_payload(payload)
    elif name == "spawn_subagent" and isinstance(payload, dict):
        arts = payload.get("artifacts")
        new_items = web_sources_from_fold_artifacts(
            arts if isinstance(arts, list) else None
        )
    if not new_items:
        return
    ctx.web_sources = merge_web_sources(ctx.web_sources, new_items)


async def apply_coalesced_sibling_tool_message(
    *,
    ctx: TurnContext,
    tc: dict[str, Any],
    name: str,
    result: ToolResult,
) -> None:
    """Ответ LLM на объединённый sibling tool_call (без повторной отправки картинок)."""
    stream_draft = ctx.stream_draft
    assert stream_draft is not None
    note = f"{COALESCED_TOOL_NOTE}\n\n{result.content[:500]}"
    await stream_draft.set_active_tool(name)
    await ctx.emit(
        "tool_done",
        {"name": name, "summary": COALESCED_TOOL_NOTE[:200], "coalesced": True},
    )
    ctx.llm_messages.append(
        {
            "role": "tool",
            "tool_call_id": tc["id"],
            "content": note,
        }
    )


async def complete_turn_after_anti_loop(
    *,
    ctx: TurnContext,
    llm_client: LLMClient,
    reasoning: str | None,
    overflow_note: str | None = None,
) -> AgentTurnResult | None:
    """Сохранить частичный ответ после лимита anti-loop."""
    from app.db.repositories import ConversationRepository, MessageRepository

    async with open_turn_session() as session:
        msg_repo = MessageRepository(session)
        conv_repo = ConversationRepository(session)
        conversation = await conv_repo.get_by_id(ctx.conversation_id)
        user_message = await msg_repo.get_by_id(ctx.user_message_id)
        if conversation is None or user_message is None:
            return None
        partial = await mp.complete_after_tool_limit(
            session,
            msg_repo=msg_repo,
            conv_repo=conv_repo,
            conversation=conversation,
            user_message=user_message,
            content_from_llm=None,
            all_image_urls=ctx.all_image_urls,
            all_image_asset_ids=ctx.all_image_asset_ids,
            media_url_rewrites=ctx.media_url_rewrites,
            tool_calls_meta=ctx.tool_calls_meta,
            emit=ctx.emit,
            llm_client=llm_client,
            llm_model=ctx.llm_model,
            existing_message_id=ctx.existing_message_id,
            overflow_note=overflow_note,
            rag_sources=ctx.rag_sources,
            web_sources=ctx.web_sources,
            reasoning=reasoning,
        )
        await session.commit()
    return partial


async def run_completion_tool_calls(
    *,
    ctx: TurnContext,
    completion: Any,
    turn_executor: ToolExecutor,
    round_idx: int,
    llm_client: LLMClient,
    complete_after_anti_loop: Callable[..., Awaitable[AgentTurnResult | None]] | None = None,
) -> AgentTurnResult | None:
    """Выполнить tool_calls; при anti-loop — только лог и мягкое завершение хода."""
    finish_anti_loop = complete_after_anti_loop or (
        lambda **kw: complete_turn_after_anti_loop(llm_client=llm_client, **kw)
    )
    stream_draft = ctx.stream_draft
    assert stream_draft is not None
    reasoning = mp.turn_reasoning(stream_draft, completion)

    parsed: list[tuple[dict[str, Any], str, dict[str, Any]]] = []
    for tc in completion.tool_calls:
        fn = tc["function"]
        parsed.append(
            (
                tc,
                fn["name"],
                llm_client.parse_tool_arguments(fn["arguments"]),
            )
        )
    batches = group_tool_call_batches(parsed)
    pending = []

    for batch in batches:
        tc, name, _args = batch.primary
        exec_args = batch.execution_args()

        try:
            ctx.tool_state.before_tool(
                name,
                exec_args,
                cancel_event=ctx.cancel_event,
            )
        except ToolAntiLoopExceeded as exc:
            log_event(
                logger,
                "anti_loop",
                str(exc),
                level=logging.WARNING,
                tool=name,
                kind=exc.kind,
            )
            for sibling_tc, sibling_name, _ in batch.entries:
                await stream_draft.set_active_tool(sibling_name)
                await ctx.emit(
                    "tool_done",
                    {
                        "name": sibling_name,
                        "summary": ANTI_LOOP_SKIP_MSG[:200],
                        "skipped": True,
                        "kind": exc.kind,
                    },
                )
                ctx.llm_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": sibling_tc["id"],
                        "content": ANTI_LOOP_SKIP_MSG,
                    }
                )
            if exc.kind == "duplicate":
                ctx.consecutive_tool_skips += 1
            should_finish = exc.kind == "max_same" or (
                exc.kind == "duplicate"
                and ctx.consecutive_tool_skips
                >= settings.max_consecutive_tool_skips
                and bool(ctx.all_image_urls)
            )
            if should_finish:
                overflow = (
                    ANTI_LOOP_EARLY_DONE_NOTE
                    if exc.kind == "duplicate"
                    else None
                )
                partial = await finish_anti_loop(
                    ctx=ctx,
                    reasoning=reasoning,
                    overflow_note=overflow,
                )
                if partial is not None:
                    return partial
                break
            continue

        pending.append(batch)

    if pending:
        executed = await asyncio.gather(
            *[
                execute_single_tool_call(
                    ctx=ctx,
                    tc=batch.primary[0],
                    name=batch.name,
                    args=batch.execution_args(),
                    turn_executor=turn_executor,
                    round_idx=round_idx,
                )
                for batch in pending
            ],
        )
        ctx.consecutive_tool_skips = 0
        for batch, (_tc, name, result) in zip(pending, executed, strict=True):
            primary_tc = batch.primary[0]
            await apply_tool_result_to_ctx(
                ctx=ctx,
                tc=primary_tc,
                name=name,
                result=result,
            )
            for sibling_tc, sibling_name, _ in batch.entries[1:]:
                await apply_coalesced_sibling_tool_message(
                    ctx=ctx,
                    tc=sibling_tc,
                    name=sibling_name,
                    result=result,
                )
    return None
