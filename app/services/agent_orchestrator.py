"""
Оркестратор диалога с LLM и инструментами.

Re-export из app.services.agent для обратной совместимости.
"""

from app.config import settings
from app.services.agent.orchestrator import AgentOrchestrator
from app.services.agent.tool_call_handler import _SD_TOOL_SEMAPHORE
from app.services.agent.types import AgentTurnResult, EventEmitter
from app.services.turn_exceptions import ToolLoopExceeded, TurnCancelled
from app.services.wd14_tag_service import tag_user_attachments

__all__ = [
    "AgentOrchestrator",
    "AgentTurnResult",
    "EventEmitter",
    "ToolLoopExceeded",
    "TurnCancelled",
    "_SD_TOOL_SEMAPHORE",
    "settings",
    "tag_user_attachments",
]
