"""Пакет оркестрации агента (LLM + tools)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.services.agent.types import AgentTurnResult, EventEmitter

if TYPE_CHECKING:
    from app.services.agent.orchestrator import AgentOrchestrator as AgentOrchestrator

__all__ = ["AgentOrchestrator", "AgentTurnResult", "EventEmitter"]


def __getattr__(name: str) -> Any:
    # message_builder ↔ agent circular import on cleanup path).
    if name == "AgentOrchestrator":
        from app.services.agent.orchestrator import AgentOrchestrator

        return AgentOrchestrator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
