"""Вспомогательные WS-события (P1.3)."""

from __future__ import annotations

import uuid
from typing import Any

from app.api.ws_manager import manager
from app.db import session as db_session
from app.services.generation_state import get_generation_state


async def emit_progress(conversation_id: uuid.UUID, payload: dict[str, Any]) -> None:
    """Прогресс хода: подпись, этап, опционально процент (SD / LLM)."""
    frame = dict(payload)
    manager.set_progress(conversation_id, frame)
    await manager.send_json(
        conversation_id,
        {"type": "progress", **frame},
    )


async def broadcast_generation_update(conversation_id: uuid.UUID) -> None:
    """Отправить актуальное состояние генерации всем вкладкам беседы."""
    async with db_session.async_session_factory() as session:
        state = await get_generation_state(session, conversation_id)
    await manager.send_json(
        conversation_id,
        {"type": "generation_update", **state},
    )


async def broadcast_gallery_update(
    reason: str,
    *,
    asset_id: str | None = None,
    count: int | None = None,
    user_id: uuid.UUID | None = None,
    **extra: Any,
) -> None:
    """Уведомить подписчиков /ws/events об изменении галереи."""
    payload: dict[str, Any] = {"type": "gallery_update", "reason": reason}
    if asset_id is not None:
        payload["asset_id"] = asset_id
    if count is not None:
        payload["count"] = count
    if user_id is not None:
        payload["user_id"] = str(user_id)
    if extra:
        payload.update(extra)
    await manager.broadcast_system(payload, target_user_id=user_id)
