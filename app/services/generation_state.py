"""Состояние фоновой генерации для REST/WS (возобновление UI после перезагрузки)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.ws_manager import manager
from app.db.models import SubagentRun
from app.db.repositories import MessageRepository, SubagentRunRepository
from app.services.agent.subagent.status import public_subagent_item


def _item_from_run(run: SubagentRun) -> dict[str, Any]:
    return public_subagent_item(
        run_id=run.id,
        role=run.role,
        status=run.status,
        depth=run.depth,
        title=None,
    )


def _items_from_draft_json(content_json: dict[str, Any] | None) -> list[dict[str, Any]]:
    raw = content_json.get("active_subagents") if isinstance(content_json, dict) else None
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        out.append(
            public_subagent_item(
                run_id=item.get("id"),
                role=str(item.get("role") or "general"),
                status=str(item.get("status") or "running"),
                depth=item.get("depth") if isinstance(item.get("depth"), int) else None,
                title=item.get("title") if isinstance(item.get("title"), str) else None,
                stage=item.get("stage") if isinstance(item.get("stage"), str) else None,
            )
        )
    return out


async def active_subagent_snapshots(
    session: AsyncSession,
    conversation_id: uuid.UUID,
) -> list[dict[str, Any]]:
    """Живые queued/running run беседы для progress / connected."""
    runs = await SubagentRunRepository(session).list_in_progress(conversation_id)
    return [_item_from_run(run) for run in runs]


async def get_generation_state(
    session: AsyncSession,
    conversation_id: uuid.UUID,
) -> dict[str, Any]:
    """
    in_progress — активная задача на сервере.
    streaming_message_id — id черновика assistant (если уже создан).
    subagents — живые субагенты хода (пусто, если нет).
    """
    in_progress = manager.is_busy(conversation_id)
    streaming_id = manager.get_streaming_message(conversation_id)
    msg_repo = MessageRepository(session)
    draft = None

    keep_id = streaming_id if in_progress else None
    await msg_repo.settle_stale_streaming_assistant_messages(
        conversation_id,
        keep_message_id=keep_id,
        preserve_last_streaming=in_progress,
    )

    if streaming_id is not None:
        current = await msg_repo.get_by_id(streaming_id)
        cj = current.content_json if current and isinstance(current.content_json, dict) else {}
        if not cj.get("streaming"):
            streaming_id = None
            manager.clear_streaming_message(conversation_id)

    if streaming_id is None:
        draft = await msg_repo.get_streaming_assistant_message(conversation_id)
        if draft is not None:
            streaming_id = draft.id
            if in_progress:
                manager.set_streaming_message(conversation_id, draft.id)
    elif streaming_id is not None:
        draft = await msg_repo.get_by_id(streaming_id)

    phase: str | None = None
    active_tool: str | None = None
    draft_subagents: list[dict[str, Any]] = []
    if streaming_id is not None:
        draft = await msg_repo.get_by_id(streaming_id)
    if draft is not None and isinstance(draft.content_json, dict):
        phase = draft.content_json.get("phase")
        active_tool = draft.content_json.get("active_tool")
        draft_subagents = _items_from_draft_json(draft.content_json)

    result: dict[str, Any] = {
        "in_progress": in_progress,
        "streaming_message_id": str(streaming_id) if streaming_id else None,
        "phase": phase,
        "active_tool": active_tool,
        "subagents": [],
    }
    progress = manager.get_progress(conversation_id)
    if progress:
        result["progress_stage"] = progress.get("stage")
        result["progress_label"] = progress.get("label")
        result["progress_detail"] = progress.get("detail")
        if "percent" in progress:
            result["progress_percent"] = progress.get("percent")
    if in_progress:
        live = await active_subagent_snapshots(session, conversation_id)
        result["subagents"] = live or draft_subagents
    return result
