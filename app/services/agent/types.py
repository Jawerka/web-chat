"""Типы оркестратора агента."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from app.db.models import Message

EventEmitter = Callable[[str, dict[str, Any]], Awaitable[None]]


@dataclass
class AgentTurnResult:
    """Итог одного хода агента."""

    assistant_text: str
    image_urls: list[str] = field(default_factory=list)
    user_message: Message | None = None
    assistant_message: Message | None = None
