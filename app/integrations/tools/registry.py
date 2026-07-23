"""Реестр инструментов LLM."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.integrations.tool_executor import ToolExecutor, ToolResult

ToolHandler = Callable[["ToolExecutor", dict[str, Any]], Awaitable["ToolResult"]]


class ToolRegistry:
    """Strategy registry для вызовов tools."""

    def __init__(self) -> None:
        self._handlers: dict[str, ToolHandler] = {}

    def register(self, name: str, handler: ToolHandler) -> None:
        self._handlers[name] = handler

    async def execute(
        self,
        name: str,
        executor: ToolExecutor,
        arguments: dict[str, Any],
    ) -> ToolResult:
        handler = self._handlers.get(name)
        if handler is None:
            raise ValueError(f"Неизвестный инструмент: {name}")
        return await handler(executor, arguments)
