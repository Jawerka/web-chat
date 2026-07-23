"""Пакет handlers инструментов LLM."""

from app.integrations.tools.registry import ToolRegistry

__all__ = ["ToolRegistry", "build_tool_registry"]


def build_tool_registry():
    from app.integrations.tools.handlers import build_tool_registry as _build

    return _build()
