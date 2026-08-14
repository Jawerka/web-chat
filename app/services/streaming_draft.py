"""
Черновик ответа ассистента во время стрима — сохранение в БД для перезагрузки страницы.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from app.config import settings
from app.db.models import MessageRole
from app.db.repositories import ConversationRepository, MessageRepository
from app.services.agent.subagent.status import public_subagent_item, title_for_role
from app.services.turn_db import open_turn_session
from app.services.turn_realtime import turn_realtime
from app.services.turn_status import STREAMING, TOOL_RUNNING, patch_active_turn_phase

logger = logging.getLogger(__name__)

EventEmitter = Callable[[str, dict[str, Any]], Awaitable[None]]


class AssistantStreamDraft:
    """Накопление текста стрима с периодической записью в БД (короткие сессии)."""

    def __init__(
        self,
        conversation_id: uuid.UUID,
        emit: EventEmitter,
    ) -> None:
        self._conversation_id = conversation_id
        self._emit = emit
        self._draft_id: uuid.UUID | None = None
        self._json_cache: dict[str, Any] = {}
        self._buffer = ""
        self._reasoning_buffer = ""
        self._flush_lock = asyncio.Lock()
        self._pending_flush = False
        self._last_flushed_len = 0
        self._is_discarded = False

    @property
    def message_id(self) -> uuid.UUID | None:
        return self._draft_id

    @property
    def message(self) -> None:
        """Устарело: ORM не хранится между сессиями; используйте message_id."""
        return None

    @property
    def text(self) -> str:
        return self._buffer

    @property
    def reasoning(self) -> str:
        return self._reasoning_buffer

    def _content_json(self) -> dict[str, Any]:
        return dict(self._json_cache)

    def _subagent_persist_fields(self) -> dict[str, Any]:
        """Поля субагентов для патчей, которые иначе затирают снимок."""
        cj = self._content_json()
        fields: dict[str, Any] = {
            "active_subagents": [
                dict(x)
                for x in (cj.get("active_subagents") or [])
                if isinstance(x, dict)
            ],
        }
        raw_subagents = cj.get("subagents")
        if raw_subagents is not None:
            fields["subagents"] = [
                dict(x) for x in raw_subagents if isinstance(x, dict)
            ]
        return fields

    def terminal_subagents_items(self) -> list[dict[str, Any]]:
        """Копия терминального снимка ``content_json.subagents`` (без мутации)."""
        return [
            dict(x)
            for x in (self._content_json().get("subagents") or [])
            if isinstance(x, dict) and x.get("id")
        ]

    async def take_terminal_subagents_snapshot(self) -> list[dict[str, Any]]:
        """Вернуть терминальный снимок и очистить ``active_subagents`` перед finalize."""
        snapshot = self.terminal_subagents_items()
        if self._draft_id is not None and not self._is_discarded:
            await self._update_content_json({"active_subagents": []})
        else:
            merged = self._content_json()
            merged["active_subagents"] = []
            self._json_cache = merged
        return snapshot

    def bind_subagent_emit(self, emit: EventEmitter) -> EventEmitter:
        """Обернуть emit: subagent_* ещё пишутся в content_json.active_subagents."""

        async def wrapped(event_type: str, payload: dict[str, Any]) -> None:
            await emit(event_type, payload)
            await self.apply_subagent_event(event_type, payload)

        return wrapped

    async def apply_subagent_event(
        self,
        event_type: str,
        payload: dict[str, Any],
    ) -> None:
        """Обновить active_subagents / subagents черновика для F5 (без пузырей worker)."""
        if event_type not in {"subagent_start", "subagent_progress", "subagent_done"}:
            return
        try:
            await self._ensure_message()
            items = [
                dict(x)
                for x in (self._content_json().get("active_subagents") or [])
                if isinstance(x, dict)
            ]
            run_id = str(payload.get("id") or "")
            if not run_id:
                return
            patch: dict[str, Any]
            if event_type == "subagent_start":
                role = str(payload.get("role") or "general")
                entry = {
                    "id": run_id,
                    "role": role,
                    "status": "running",
                    "title": str(payload.get("title") or title_for_role(role)),
                }
                if payload.get("depth") is not None:
                    entry["depth"] = payload.get("depth")
                items = [x for x in items if str(x.get("id")) != run_id]
                items.append(entry)
                patch = {"active_subagents": items}
            elif event_type == "subagent_progress":
                updated = False
                for item in items:
                    if str(item.get("id")) != run_id:
                        continue
                    if payload.get("stage"):
                        item["stage"] = payload.get("stage")
                    if payload.get("detail"):
                        item["detail"] = payload.get("detail")
                    item["status"] = item.get("status") or "running"
                    updated = True
                    break
                if not updated:
                    return
                patch = {"active_subagents": items}
            else:
                prior = next(
                    (x for x in items if str(x.get("id")) == run_id),
                    None,
                )
                items = [x for x in items if str(x.get("id")) != run_id]
                role = str(
                    (prior or {}).get("role")
                    or payload.get("role")
                    or "general"
                )
                prior_title = (prior or {}).get("title")
                title = prior_title if isinstance(prior_title, str) else None
                prior_depth = (prior or {}).get("depth")
                depth = prior_depth if isinstance(prior_depth, int) else None
                status = str(payload.get("status") or "succeeded")
                summary = payload.get("summary")
                if summary is not None:
                    summary = str(summary)
                terminal = public_subagent_item(
                    run_id=run_id,
                    role=role,
                    status=status,
                    depth=depth,
                    title=title,
                    summary=summary,
                )
                subagents = [
                    dict(x)
                    for x in (self._content_json().get("subagents") or [])
                    if isinstance(x, dict)
                ]
                subagents = [x for x in subagents if str(x.get("id")) != run_id]
                subagents.append(terminal)
                patch = {
                    "active_subagents": items,
                    "subagents": subagents,
                }
            await self._update_content_json(patch)
        except Exception:
            logger.exception("AssistantStreamDraft: active_subagents update failed")

    async def set_active_subagents(self, items: list[dict[str, Any]]) -> None:
        """Записать снимок живых субагентов в content_json черновика."""
        await self._ensure_message()
        await self._update_content_json({"active_subagents": list(items)})

    async def _ensure_message(self) -> uuid.UUID:
        """Гарантировать черновик assistant в БД."""
        if self._draft_id is not None:
            return self._draft_id
        async with open_turn_session() as session:
            msg_repo = MessageRepository(session)
            conv_repo = ConversationRepository(session)
            stale = await msg_repo.settle_stale_streaming_assistant_messages(
                self._conversation_id,
                keep_message_id=None,
            )
            if stale:
                logger.info(
                    "Снят streaming с %d зависших черновиков (conv=%s)",
                    stale,
                    self._conversation_id,
                )
            initial_json = patch_active_turn_phase(
                {
                    "images": [],
                    "image_asset_ids": [],
                    "streaming": True,
                    **self._subagent_persist_fields(),
                },
                turn_phase=STREAMING,
                legacy_phase="text",
            )
            self._json_cache = dict(initial_json)
            message = await msg_repo.create(
                conversation_id=self._conversation_id,
                role=MessageRole.ASSISTANT,
                content_text="",
                content_json=initial_json,
            )
            conv = await conv_repo.get_by_id(self._conversation_id)
            if conv is not None:
                await conv_repo.touch(conv)
            await session.commit()
            self._draft_id = message.id
        turn_realtime().set_streaming_message(self._conversation_id, self._draft_id)
        await self._emit(
            "assistant_draft",
            {"assistant_message_id": str(self._draft_id)},
        )
        logger.info("Черновик ответа %s создан", self._draft_id)
        return self._draft_id

    async def _update_content_json(self, patch: dict[str, Any]) -> None:
        if self._draft_id is None or self._is_discarded:
            return
        async with self._flush_lock:
            if self._draft_id is None or self._is_discarded:
                return
            merged = self._content_json()
            merged.update(patch)
            self._json_cache = merged
            async with open_turn_session() as session:
                msg_repo = MessageRepository(session)
                conv_repo = ConversationRepository(session)
                message = await msg_repo.get_by_id(self._draft_id)
                if message is None:
                    return
                await msg_repo.update_content(
                    message,
                    content_text=self._buffer,
                    content_json=merged,
                )
                conv = await conv_repo.get_by_id(self._conversation_id)
                if conv is not None:
                    await conv_repo.touch(conv)
                await session.commit()

    async def on_reasoning_delta(self, chunk: str) -> None:
        if not chunk:
            return
        self._reasoning_buffer += chunk
        if self._draft_id is None:
            await self._ensure_message()
        await self._emit("reasoning_delta", {"content": chunk})

    async def on_delta(self, chunk: str) -> None:
        if not chunk:
            return
        self._buffer += chunk
        if self._draft_id is None:
            await self._ensure_message()
        elif self._content_json().get("phase") == "tool":
            await self._update_content_json(
                patch_active_turn_phase(
                    {"active_tool": None, **self._subagent_persist_fields()},
                    turn_phase=STREAMING,
                    legacy_phase="text",
                ),
            )
        await self._emit("text_delta", {"content": chunk})
        self._pending_flush = True
        asyncio.create_task(self._debounced_flush())
        if len(self._buffer) - self._last_flushed_len >= settings.stream_flush_min_bytes:
            asyncio.create_task(self._flush_safe())

    async def _debounced_flush(self) -> None:
        await asyncio.sleep(0.35)
        if self._is_discarded or not self._pending_flush:
            return
        self._pending_flush = False
        try:
            await self.flush()
        except Exception:
            logger.exception("AssistantStreamDraft: debounced flush failed")

    async def _flush_safe(self) -> None:
        try:
            await self.flush()
        except Exception:
            logger.exception("AssistantStreamDraft: flush task failed")

    async def flush(self) -> None:
        if self._draft_id is None or self._is_discarded:
            return
        async with self._flush_lock:
            if self._draft_id is None or self._is_discarded:
                return
            async with open_turn_session() as session:
                msg_repo = MessageRepository(session)
                conv_repo = ConversationRepository(session)
                message = await msg_repo.get_by_id(self._draft_id)
                if message is None:
                    return
                await msg_repo.update_content(
                    message,
                    content_text=self._buffer,
                )
                conv = await conv_repo.get_by_id(self._conversation_id)
                if conv is not None:
                    await conv_repo.touch(conv)
                await session.commit()
            self._last_flushed_len = len(self._buffer)

    async def enter_tool_round(self, active_tool: str | None = None) -> None:
        await self._ensure_message()
        cj = self._content_json()
        patch = patch_active_turn_phase(
            {
                "streaming": True,
                "active_tool": active_tool,
                "images": cj.get("images") or [],
                "image_asset_ids": cj.get("image_asset_ids") or [],
                **self._subagent_persist_fields(),
            },
            turn_phase=TOOL_RUNNING,
            legacy_phase="tool",
        )
        await self._update_content_json(patch)
        if self._draft_id is not None:
            turn_realtime().set_streaming_message(self._conversation_id, self._draft_id)
        logger.info(
            "Черновик %s: фаза tool (%s)",
            self._draft_id,
            active_tool,
        )

    async def set_active_tool(self, name: str) -> None:
        if self._draft_id is None:
            return
        await self._update_content_json(
            patch_active_turn_phase(
                {"active_tool": name},
                turn_phase=TOOL_RUNNING,
                legacy_phase="tool",
            ),
        )

    async def add_images(
        self,
        urls: list[str],
        asset_ids: list[str] | None = None,
    ) -> None:
        from app.services.message_builder import canonical_stored_image_urls

        canonical = canonical_stored_image_urls(urls, asset_ids)
        if self._draft_id is None or not canonical and not asset_ids:
            return
        cj = self._content_json()
        aids = list(cj.get("image_asset_ids") or [])
        if asset_ids:
            for aid in asset_ids:
                if aid not in aids:
                    aids.append(aid)
        images = canonical_stored_image_urls(
            list(cj.get("images") or []) + canonical,
            aids,
        )
        await self._update_content_json(
            {
                "images": images,
                "image_asset_ids": aids,
                "streaming": True,
            }
        )
