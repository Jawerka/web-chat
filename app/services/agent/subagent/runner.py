"""Isolated in-process subagent turn (fresh context, own tool rounds)."""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from app.config import settings
from app.db import session as db_session
from app.db.models import SubagentRunStatus
from app.db.repositories import SubagentRunRepository
from app.integrations.llm_client import LLMClient, LLMCompletion, LLMError
from app.integrations.tool_definitions import TOOL_DEFINITIONS
from app.integrations.tool_executor import ToolExecutor, ToolResult
from app.services.agent.subagent.folding import (
    artifacts_from_images,
    artifacts_from_web_search_payload,
    document_artifact,
    fold_subagent_result,
    fold_to_parent_tool_content,
    quotes_from_extract,
    quotes_from_web_search_payload,
    strip_raw_extract_from_summary,
)
from app.services.agent.subagent.limits import (
    SLOT_ACQUIRED,
    SLOT_CANCELLED,
    acquire_subagent_slot,
    child_depth,
    depth_exceeded,
    make_subagent_slot,
    run_timeout_sec,
    slot_wait_timeout_sec,
)
from app.services.agent.subagent.roles import RoleProfile, get_role_profile, max_role_tool_rounds
from app.services.agent.subagent.status import title_for_role
from app.services.conversation_tool_state import ConversationToolState
from app.services.message_builder import canonical_stored_image_urls, finalize_assistant_text
from app.services.turn_exceptions import ToolAntiLoopExceeded, TurnCancelled
from app.services.user_progress import is_sd_tool

logger = logging.getLogger(__name__)

ProgressEmit = Callable[[dict[str, Any]], Awaitable[None]]
ImageEmit = Callable[[list[str], list[str] | None], Awaitable[None]]
EventEmit = Callable[[str, dict[str, Any]], Awaitable[None]]

_TRACE_ARG_CHARS = 200
_TRACE_RESULT_CHARS = 400
_TASK_USER_MAX = 8000


def _now() -> datetime:
    return datetime.now(UTC)


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    if limit <= 1:
        return "…"
    return text[: limit - 1] + "…"


def _trace_args(args: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in args.items():
        raw = str(value)
        out[key] = _clip(raw, _TRACE_ARG_CHARS)
    return out


def _tools_for_profile(profile: RoleProfile) -> list[dict[str, Any]]:
    allowed = set(profile.tool_names)
    return [copy.deepcopy(t) for t in TOOL_DEFINITIONS if t["function"]["name"] in allowed]


def _build_user_task(
    task: str,
    brief: str | None,
    attachment_ids: list[str],
    image_urls: list[str],
    urls: list[str],
) -> str:
    parts = [_clip((task or "").strip(), _TASK_USER_MAX)]
    if brief and str(brief).strip():
        parts.append("Brief:\n" + _clip(str(brief).strip(), settings.max_subagent_brief_chars))
    if attachment_ids:
        parts.append("attachment_ids: " + ", ".join(str(x) for x in attachment_ids))
    if image_urls:
        parts.append("image_urls:\n" + "\n".join(str(x) for x in image_urls))
    if urls:
        parts.append("urls:\n" + "\n".join(str(x) for x in urls))
    return "\n\n".join(p for p in parts if p)


def _merge_tool_images(
    result: ToolResult,
    urls: list[str],
    aids: list[str],
) -> None:
    for url in result.image_urls or []:
        if url and url not in urls:
            urls.append(url)
    for aid in result.image_asset_ids or []:
        if aid and aid not in aids:
            aids.append(aid)


def _ingest_document_tool_result(
    name: str,
    args: dict[str, Any],
    content: str,
    quotes: list[str],
    artifacts: list[dict[str, Any]],
    extracts: list[str],
) -> None:
    """Collect quotes/artifacts from document/web tools; keep raw extract off parent fold."""
    if name == "extract_text":
        extracts.append(content or "")
        art = document_artifact(str(args.get("attachment_id") or ""))
        if art and art not in artifacts:
            artifacts.append(art)
        for quote in quotes_from_extract(content or ""):
            if quote not in quotes:
                quotes.append(quote)
        return
    if name == "fetch_url":
        try:
            payload = json.loads(content or "")
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict) or payload.get("status") == "rejected":
            return
        page_text = str(payload.get("text") or "")
        if page_text:
            extracts.append(page_text)
            for quote in quotes_from_extract(page_text):
                if quote not in quotes:
                    quotes.append(quote)
        page_url = str(payload.get("url") or args.get("url") or "").strip()
        if page_url:
            art = {"kind": "url", "url": page_url}
            if art not in artifacts:
                artifacts.append(art)
        return
    if name == "web_search":
        for quote in quotes_from_web_search_payload(content or ""):
            if quote not in quotes:
                quotes.append(quote)
        for art in artifacts_from_web_search_payload(content or ""):
            if art not in artifacts:
                artifacts.append(art)
        return
    if name != "search_conversation_documents":
        return
    for quote in quotes_from_extract(content or ""):
        if quote not in quotes:
            quotes.append(quote)
    try:
        payload = json.loads(content or "")
    except json.JSONDecodeError:
        return
    if not isinstance(payload, dict):
        return
    for hit in payload.get("hits") or []:
        if not isinstance(hit, dict):
            continue
        art = document_artifact(str(hit.get("attachment_id") or ""))
        if art and art not in artifacts:
            artifacts.append(art)


def _fold_worker_outcome(
    *,
    status: str,
    summary: str,
    run_id: uuid.UUID,
    role: str,
    depth: int,
    collected_urls: list[str],
    collected_aids: list[str],
    collected_quotes: list[str],
    collected_doc_artifacts: list[dict[str, Any]],
    collected_extracts: list[str],
    error: str | None = None,
) -> dict[str, Any]:
    cleaned = strip_raw_extract_from_summary(summary, collected_extracts)
    if not cleaned:
        if collected_extracts or collected_quotes:
            cleaned = "Document processed; see quotes."
        else:
            cleaned = (summary or "").strip() or "Subagent finished without text"
    artifacts = artifacts_from_images(collected_urls, collected_aids) + list(
        collected_doc_artifacts,
    )
    return fold_subagent_result(
        status=status,
        summary=cleaned,
        run_id=run_id,
        role=role,
        depth=depth,
        artifacts=artifacts,
        quotes=collected_quotes,
        error=error,
    )


async def _load_parent_tool_names(
    conversation_id: uuid.UUID,
) -> tuple[str, ...] | None:
    """Tools пресета беседы; None = неизвестный slug (полный IMAGE_TOOLS)."""
    from app.db.repositories import ConversationRepository, PresetRepository
    from app.integrations.tool_definitions import PRESET_TOOL_NAMES

    async with db_session.async_session_factory() as session:
        conv = await ConversationRepository(session).get_by_id(conversation_id)
        if conv is None:
            return None
        preset = await PresetRepository(session).get_by_id(conv.preset_id)
        if preset is None:
            return None
        return PRESET_TOOL_NAMES.get(preset.slug)


def _empty_fold(
    *,
    status: str,
    summary: str,
    run_id: uuid.UUID | str,
    role: str,
    depth: int,
    error: str | None = None,
    artifacts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return fold_subagent_result(
        status=status,
        summary=summary,
        run_id=run_id,
        role=role or "general",
        depth=max(1, int(depth)),
        error=error,
        artifacts=artifacts,
    )


class SubagentRunner:
    """Run one isolated worker turn; parent receives folded JSON only."""

    def __init__(
        self,
        *,
        llm: LLMClient | None = None,
        sd_webui_url: str | None = None,
    ) -> None:
        self._llm = llm
        self._sd_webui_url = sd_webui_url
        self._event_emit: EventEmit | None = None

    def _llm_client(self) -> LLMClient:
        return self._llm or LLMClient()

    async def run(
        self,
        *,
        conversation_id: uuid.UUID | None,
        source_user_message_id: uuid.UUID | None,
        parent_depth: int,
        role: str,
        task: str,
        brief: str | None = None,
        attachment_ids: list[str] | None = None,
        image_urls: list[str] | None = None,
        urls: list[str] | None = None,
        parent_run_id: uuid.UUID | None = None,
        cancel_event: asyncio.Event | None = None,
        emit: EventEmit | None = None,
        tool_state: ConversationToolState | None = None,
        slot: asyncio.Semaphore | None = None,
        slot_held: bool = False,
        llm_model: str | None = None,
        emit_progress: ProgressEmit | None = None,
        emit_image: ImageEmit | None = None,
        parent_tool_names: tuple[str, ...] | list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Persist SubagentRun, run a fresh LLM loop, return fold (never trace_json).

        slot_held=True: caller already acquired `slot` (handle_spawn_subagent).
        """
        self._event_emit = emit
        cancel_event = cancel_event or asyncio.Event()
        attachments = list(attachment_ids or [])
        images = list(image_urls or [])
        page_urls = list(urls or [])
        depth = child_depth(parent_depth)
        role_key = (role or "").strip().lower()
        shared_state = tool_state or ConversationToolState()
        resolved_parent_tools = (
            tuple(parent_tool_names) if parent_tool_names is not None else None
        )

        if conversation_id is None or source_user_message_id is None:
            return _empty_fold(
                status="rejected",
                summary="spawn_subagent requires conversation and source user message",
                run_id=uuid.uuid4(),
                role=role_key or "general",
                depth=max(1, depth),
                error="missing_conversation_context",
            )

        if resolved_parent_tools is None and role_key == "image":
            resolved_parent_tools = await _load_parent_tool_names(conversation_id)

        try:
            profile = get_role_profile(
                role_key,
                depth=depth,
                parent_tool_names=resolved_parent_tools,
            )
        except ValueError as exc:
            return await self._persist_rejected(
                conversation_id=conversation_id,
                source_user_message_id=source_user_message_id,
                parent_run_id=parent_run_id,
                depth=depth,
                role=role_key or "general",
                task=task,
                brief=brief,
                error=str(exc),
                summary=f"Unknown subagent role: {role}",
            )

        if depth_exceeded(parent_depth):
            # data-model: depth > MAX не вставляется
            return await self.reject_spawn(
                conversation_id=conversation_id,
                source_user_message_id=source_user_message_id,
                parent_run_id=parent_run_id,
                parent_depth=parent_depth,
                role=profile.name,
                task=task,
                brief=brief,
                error="max_subagent_depth",
                summary=(
                    f"Subagent depth {depth} exceeds maximum "
                    f"{settings.max_subagent_depth}"
                ),
            )

        async with db_session.async_session_factory() as session:
            repo = SubagentRunRepository(session)
            run = await repo.create(
                conversation_id=conversation_id,
                source_user_message_id=source_user_message_id,
                depth=depth,
                role=profile.name,
                task=task or "",
                brief=brief,
                parent_run_id=parent_run_id,
                status=SubagentRunStatus.QUEUED.value,
            )
            await session.commit()
            run_id = run.id

        await self._emit_start(
            run_id=run_id,
            parent_run_id=parent_run_id,
            role=profile.name,
            depth=depth,
        )

        if cancel_event.is_set():
            fold = await self._finalize(
                run_id,
                status=SubagentRunStatus.CANCELLED.value,
                summary="Cancelled before start",
                role=profile.name,
                depth=depth,
                error="cancelled",
                trace={"rounds": []},
            )
            await self._cancel_descendants(run_id)
            return fold

        gate = slot if slot is not None else make_subagent_slot()
        acquired_here = False
        try:
            if not slot_held:
                outcome = await acquire_subagent_slot(
                    gate,
                    timeout=slot_wait_timeout_sec(),
                    cancel_event=cancel_event,
                )
                if outcome != SLOT_ACQUIRED:
                    error = (
                        "cancelled"
                        if outcome == SLOT_CANCELLED
                        else "slot_limit"
                    )
                    status = (
                        SubagentRunStatus.CANCELLED.value
                        if outcome == SLOT_CANCELLED
                        else SubagentRunStatus.REJECTED.value
                    )
                    summary = (
                        "Cancelled while waiting for a subagent slot"
                        if outcome == SLOT_CANCELLED
                        else "No free subagent slot (limit reached)"
                    )
                    return await self._finalize(
                        run_id,
                        status=status,
                        summary=summary,
                        role=profile.name,
                        depth=depth,
                        error=error,
                        trace={"rounds": [], "error": error},
                    )
                acquired_here = True
            return await asyncio.wait_for(
                self._run_isolated(
                    run_id=run_id,
                    profile=profile,
                    depth=depth,
                    task=task,
                    brief=brief,
                    attachments=attachments,
                    images=images,
                    page_urls=page_urls,
                    conversation_id=conversation_id,
                    source_user_message_id=source_user_message_id,
                    cancel_event=cancel_event,
                    shared_state=shared_state,
                    slot=gate,
                    llm_model=llm_model,
                    emit_progress=emit_progress,
                    emit_image=emit_image,
                    emit=emit,
                ),
                timeout=run_timeout_sec(),
            )
        except TimeoutError:
            fold = await self._finalize(
                run_id,
                status=SubagentRunStatus.FAILED.value,
                summary="Subagent timed out",
                role=profile.name,
                depth=depth,
                error="timeout",
                trace={"rounds": [], "error": "timeout"},
            )
            await self._cancel_descendants(run_id)
            return fold
        except TurnCancelled:
            fold = await self._finalize(
                run_id,
                status=SubagentRunStatus.CANCELLED.value,
                summary="Cancelled during run",
                role=profile.name,
                depth=depth,
                error="cancelled",
                trace={"rounds": []},
            )
            await self._cancel_descendants(run_id)
            return fold
        except Exception as exc:
            logger.exception("SubagentRunner failed run_id=%s", run_id)
            return await self._finalize(
                run_id,
                status=SubagentRunStatus.FAILED.value,
                summary=f"Subagent failed: {exc}",
                role=profile.name,
                depth=depth,
                error=str(exc)[:500],
                trace={"rounds": [], "error": str(exc)[:500]},
            )
        finally:
            if acquired_here:
                gate.release()
            self._event_emit = None

    async def _run_isolated(
        self,
        *,
        run_id: uuid.UUID,
        profile: RoleProfile,
        depth: int,
        task: str,
        brief: str | None,
        attachments: list[str],
        images: list[str],
        page_urls: list[str],
        conversation_id: uuid.UUID,
        source_user_message_id: uuid.UUID,
        cancel_event: asyncio.Event,
        shared_state: ConversationToolState,
        slot: asyncio.Semaphore,
        llm_model: str | None,
        emit_progress: ProgressEmit | None,
        emit_image: ImageEmit | None,
        emit: EventEmit | None = None,
    ) -> dict[str, Any]:
        async with db_session.async_session_factory() as session:
            repo = SubagentRunRepository(session)
            run = await repo.get_by_id(run_id)
            if run is None:
                raise RuntimeError("subagent_run_missing")
            await repo.update_status(
                run,
                SubagentRunStatus.RUNNING.value,
                started_at=_now(),
            )
            await session.commit()

        if emit is not None:
            self._event_emit = emit

        user_task = _build_user_task(task, brief, attachments, images, page_urls)
        llm_messages: list[dict[str, Any]] = [
            {"role": "system", "content": profile.system_prompt},
            {"role": "user", "content": user_task},
        ]
        role_tools = _tools_for_profile(profile)
        llm = self._llm_client()
        worker_executor = ToolExecutor(
            conversation_id=conversation_id,
            sd_webui_url=self._sd_webui_url,
            source_user_message_id=source_user_message_id,
            cancel_event=cancel_event,
            emit_progress=emit_progress,
            emit_image=emit_image,
            emit=emit,
            tool_state=shared_state,
            subagent_slot=slot,
            subagent_depth=depth,
            subagent_run_id=run_id,
            subagent_role=profile.name,
            llm=llm,
        )

        trace_rounds: list[dict[str, Any]] = []
        assistant_text = ""
        collected_urls: list[str] = []
        collected_aids: list[str] = []
        collected_quotes: list[str] = []
        collected_doc_artifacts: list[dict[str, Any]] = []
        collected_extracts: list[str] = []
        max_rounds = max_role_tool_rounds()

        for round_idx in range(max_rounds):
            if cancel_event.is_set():
                raise TurnCancelled("Генерация отменена")
            await self._emit_progress_stage(run_id, "llm")
            try:
                completion = await self._complete_or_cancel(
                    llm,
                    llm_messages,
                    role_tools,
                    llm_model,
                    cancel_event,
                )
            except LLMError as exc:
                fold = _fold_worker_outcome(
                    status=SubagentRunStatus.FAILED.value,
                    summary=f"LLM error: {exc}",
                    run_id=run_id,
                    role=profile.name,
                    depth=depth,
                    collected_urls=collected_urls,
                    collected_aids=collected_aids,
                    collected_quotes=collected_quotes,
                    collected_doc_artifacts=collected_doc_artifacts,
                    collected_extracts=collected_extracts,
                    error=str(exc)[:500],
                )
                return await self._finalize(
                    run_id,
                    status=SubagentRunStatus.FAILED.value,
                    summary=fold.get("summary") or f"LLM error: {exc}",
                    role=profile.name,
                    depth=depth,
                    error=str(exc)[:500],
                    trace={"rounds": trace_rounds, "assistant_text": assistant_text},
                    result_json=fold,
                )

            if not completion.tool_calls:
                assistant_text = (completion.content or "").strip()
                break

            llm_messages.append(
                {
                    "role": "assistant",
                    "content": completion.content,
                    "tool_calls": completion.tool_calls,
                }
            )
            await self._execute_worker_tools(
                run_id=run_id,
                completion=completion,
                llm=llm,
                worker_executor=worker_executor,
                llm_messages=llm_messages,
                shared_state=shared_state,
                cancel_event=cancel_event,
                trace_rounds=trace_rounds,
                round_idx=round_idx,
                emit_image=emit_image,
                collected_urls=collected_urls,
                collected_aids=collected_aids,
                collected_quotes=collected_quotes,
                collected_doc_artifacts=collected_doc_artifacts,
                collected_extracts=collected_extracts,
            )
        else:
            assistant_text = assistant_text or "Reached subagent tool-round limit"
            await self._emit_progress_stage(run_id, "fold")
            fold = _fold_worker_outcome(
                status=SubagentRunStatus.FAILED.value,
                summary=finalize_assistant_text(assistant_text) or assistant_text,
                run_id=run_id,
                role=profile.name,
                depth=depth,
                collected_urls=collected_urls,
                collected_aids=collected_aids,
                collected_quotes=collected_quotes,
                collected_doc_artifacts=collected_doc_artifacts,
                collected_extracts=collected_extracts,
                error="tool_loop_exceeded",
            )
            return await self._finalize(
                run_id,
                status=SubagentRunStatus.FAILED.value,
                summary=fold.get("summary") or assistant_text,
                role=profile.name,
                depth=depth,
                error="tool_loop_exceeded",
                trace={"rounds": trace_rounds, "assistant_text": assistant_text},
                result_json=fold,
            )

        if cancel_event.is_set():
            raise TurnCancelled("Генерация отменена")

        await self._emit_progress_stage(run_id, "fold")
        summary = finalize_assistant_text(assistant_text) or (
            assistant_text or "Subagent finished without text"
        )
        fold = _fold_worker_outcome(
            status=SubagentRunStatus.SUCCEEDED.value,
            summary=summary,
            run_id=run_id,
            role=profile.name,
            depth=depth,
            collected_urls=collected_urls,
            collected_aids=collected_aids,
            collected_quotes=collected_quotes,
            collected_doc_artifacts=collected_doc_artifacts,
            collected_extracts=collected_extracts,
        )
        return await self._finalize(
            run_id,
            status=SubagentRunStatus.SUCCEEDED.value,
            summary=fold.get("summary") or summary,
            role=profile.name,
            depth=depth,
            error=None,
            trace={"rounds": trace_rounds, "assistant_text": _clip(assistant_text, 2000)},
            result_json=fold,
        )

    async def _execute_worker_tools(
        self,
        *,
        run_id: uuid.UUID,
        completion: LLMCompletion,
        llm: LLMClient,
        worker_executor: ToolExecutor,
        llm_messages: list[dict[str, Any]],
        shared_state: ConversationToolState,
        cancel_event: asyncio.Event,
        trace_rounds: list[dict[str, Any]],
        round_idx: int,
        emit_image: ImageEmit | None,
        collected_urls: list[str],
        collected_aids: list[str],
        collected_quotes: list[str],
        collected_doc_artifacts: list[dict[str, Any]],
        collected_extracts: list[str],
    ) -> None:
        from app.services.agent.tool_call_handler import _SD_TOOL_SEMAPHORE

        for tc in completion.tool_calls:
            fn = tc["function"]
            name = fn["name"]
            await self._emit_progress_stage(run_id, "tool", detail=name)
            try:
                args = llm.parse_tool_arguments(fn["arguments"])
            except LLMError:
                args = {}
            if cancel_event.is_set():
                raise TurnCancelled("Генерация отменена")
            try:
                shared_state.before_tool(name, args, cancel_event=cancel_event)
            except ToolAntiLoopExceeded as exc:
                result = ToolResult(content=str(exc), image_urls=[])
            else:
                try:
                    if is_sd_tool(name):
                        async with _SD_TOOL_SEMAPHORE:
                            result = await worker_executor.run(name, args)
                    else:
                        result = await worker_executor.run(name, args)
                except TurnCancelled:
                    raise
                except Exception as exc:
                    result = ToolResult(
                        content=f"Ошибка инструмента {name}: {exc}",
                        image_urls=[],
                    )
            _merge_tool_images(result, collected_urls, collected_aids)
            _ingest_document_tool_result(
                name,
                args,
                result.content or "",
                collected_quotes,
                collected_doc_artifacts,
                collected_extracts,
            )
            if (
                emit_image is not None
                and not result.images_streamed
                and result.image_urls
            ):
                canonical = canonical_stored_image_urls(
                    result.image_urls,
                    result.image_asset_ids,
                )
                if canonical:
                    await emit_image(canonical, result.image_asset_ids)
            trace_rounds.append(
                {
                    "round": round_idx + 1,
                    "tool": name,
                    "args": _trace_args(args),
                    "result_preview": _clip(result.content or "", _TRACE_RESULT_CHARS),
                }
            )
            llm_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.get("id") or f"call_{round_idx}",
                    "content": result.content,
                }
            )

    async def _complete_or_cancel(
        self,
        llm: LLMClient,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        model: str | None,
        cancel_event: asyncio.Event,
    ) -> LLMCompletion:
        if cancel_event.is_set():
            raise TurnCancelled("Генерация отменена")
        llm_task = asyncio.create_task(
            llm.complete(messages, tools=tools, model=model),
        )
        cancel_task = asyncio.create_task(cancel_event.wait())
        try:
            _done, _pending = await asyncio.wait(
                {llm_task, cancel_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if cancel_event.is_set():
                llm_task.cancel()
                try:
                    await llm_task
                except (asyncio.CancelledError, Exception):
                    pass
                raise TurnCancelled("Генерация отменена")
            return llm_task.result()
        finally:
            if not cancel_task.done():
                cancel_task.cancel()

    async def _emit_event(self, event_type: str, payload: dict[str, Any]) -> None:
        emit = self._event_emit
        if emit is None:
            return
        try:
            await emit(event_type, payload)
        except Exception:
            logger.exception("SubagentRunner emit failed type=%s", event_type)

    async def _emit_start(
        self,
        *,
        run_id: uuid.UUID,
        parent_run_id: uuid.UUID | None,
        role: str,
        depth: int,
    ) -> None:
        await self._emit_event(
            "subagent_start",
            {
                "id": str(run_id),
                "parent_id": str(parent_run_id) if parent_run_id else None,
                "role": role,
                "depth": depth,
                "title": title_for_role(role),
            },
        )

    async def _emit_progress_stage(
        self,
        run_id: uuid.UUID,
        stage: str,
        detail: str | None = None,
    ) -> None:
        payload: dict[str, Any] = {"id": str(run_id), "stage": stage}
        if detail:
            payload["detail"] = detail
        await self._emit_event("subagent_progress", payload)

    async def _emit_done(self, run_id: uuid.UUID, status: str, summary: str) -> None:
        await self._emit_event(
            "subagent_done",
            {
                "id": str(run_id),
                "status": status,
                "summary": _clip(summary or "", 500),
            },
        )

    async def reject_spawn(
        self,
        *,
        conversation_id: uuid.UUID | None,
        source_user_message_id: uuid.UUID | None,
        parent_run_id: uuid.UUID | None,
        parent_depth: int,
        role: str,
        task: str,
        brief: str | None,
        error: str,
        summary: str,
        status: str = SubagentRunStatus.REJECTED.value,
        emit: EventEmit | None = None,
    ) -> dict[str, Any]:
        """Reject without LLM. Depth > max is not inserted."""
        if emit is not None:
            self._event_emit = emit
        depth = child_depth(parent_depth)
        role_key = (role or "").strip().lower() or "general"
        skip_insert = (
            depth_exceeded(parent_depth)
            or conversation_id is None
            or source_user_message_id is None
        )
        if skip_insert:
            terminal = (
                SubagentRunStatus.CANCELLED.value
                if status == SubagentRunStatus.CANCELLED.value
                else SubagentRunStatus.REJECTED.value
            )
            return _empty_fold(
                status=terminal,
                summary=summary,
                run_id=uuid.uuid4(),
                role=role_key,
                depth=max(1, depth),
                error=error,
            )
        return await self._persist_rejected(
            conversation_id=conversation_id,
            source_user_message_id=source_user_message_id,
            parent_run_id=parent_run_id,
            depth=depth,
            role=role_key,
            task=task,
            brief=brief,
            error=error,
            summary=summary,
            status=status,
        )

    async def _cancel_descendants(self, parent_run_id: uuid.UUID) -> None:
        """Mark queued/running children cancelled (shared cancel_event + DB)."""
        async with db_session.async_session_factory() as session:
            repo = SubagentRunRepository(session)
            children = await repo.list_by_parent_run_id(parent_run_id)
            child_ids: list[uuid.UUID] = []
            for child in children:
                if child.status not in (
                    SubagentRunStatus.QUEUED.value,
                    SubagentRunStatus.RUNNING.value,
                ):
                    continue
                fold = _empty_fold(
                    status=SubagentRunStatus.CANCELLED.value,
                    summary="Cancelled because parent run was cancelled",
                    run_id=child.id,
                    role=child.role,
                    depth=child.depth,
                    error="cancelled",
                )
                await repo.update_status(
                    child,
                    SubagentRunStatus.CANCELLED.value,
                    result_summary=fold.get("summary"),
                    result_json=copy.deepcopy(fold),
                    error_message="cancelled",
                    finished_at=_now(),
                )
                child_ids.append(child.id)
            await session.commit()
        for child_id in child_ids:
            await self._emit_done(
                child_id,
                SubagentRunStatus.CANCELLED.value,
                "Cancelled because parent run was cancelled",
            )
            await self._cancel_descendants(child_id)

    async def _persist_rejected(
        self,
        *,
        conversation_id: uuid.UUID,
        source_user_message_id: uuid.UUID,
        parent_run_id: uuid.UUID | None,
        depth: int,
        role: str,
        task: str,
        brief: str | None,
        error: str,
        summary: str,
        status: str = SubagentRunStatus.REJECTED.value,
    ) -> dict[str, Any]:
        async with db_session.async_session_factory() as session:
            repo = SubagentRunRepository(session)
            run = await repo.create(
                conversation_id=conversation_id,
                source_user_message_id=source_user_message_id,
                depth=max(1, min(depth, int(settings.max_subagent_depth))),
                role=role or "general",
                task=task or "",
                brief=brief,
                parent_run_id=parent_run_id,
                status=status,
            )
            fold = copy.deepcopy(
                _empty_fold(
                    status=status,
                    summary=summary,
                    run_id=run.id,
                    role=role or "general",
                    depth=max(1, depth),
                    error=error,
                )
            )
            fold["run_id"] = str(run.id)
            await repo.update_status(
                run,
                status,
                result_summary=fold.get("summary"),
                result_json=fold,
                error_message=error,
                finished_at=_now(),
            )
            await session.commit()
            await self._emit_start(
                run_id=run.id,
                parent_run_id=parent_run_id,
                role=role or "general",
                depth=max(1, depth),
            )
            await self._emit_done(
                run.id,
                status,
                fold.get("summary") or summary,
            )
            return fold

    async def _finalize(
        self,
        run_id: uuid.UUID,
        *,
        status: str,
        summary: str,
        role: str,
        depth: int,
        error: str | None,
        trace: dict[str, Any],
        result_json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        fold = copy.deepcopy(
            result_json
            or _empty_fold(
                status=status,
                summary=summary,
                run_id=run_id,
                role=role,
                depth=depth,
                error=error,
            )
        )
        fold["run_id"] = str(run_id)
        async with db_session.async_session_factory() as session:
            repo = SubagentRunRepository(session)
            run = await repo.get_by_id(run_id)
            if run is not None and run.id == run_id:
                await repo.update_status(
                    run,
                    status,
                    result_summary=fold.get("summary"),
                    result_json=fold,
                    trace_json=copy.deepcopy(trace),
                    error_message=error,
                    finished_at=_now(),
                )
                await session.commit()
        await self._emit_done(run_id, status, fold.get("summary") or summary)
        return fold


def parent_tool_content(fold: dict[str, Any]) -> str:
    """Tool-result string for the parent LLM (fold only)."""
    return fold_to_parent_tool_content(fold)
