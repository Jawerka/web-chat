"""Субагенты координатора: изолированный ход, свёртка, роли."""

from __future__ import annotations

from typing import Any

from app.services.agent.subagent.folding import (
    SubagentResult,
    cap_coordinator_tool_result,
    fold_subagent_result,
    fold_to_parent_tool_content,
)
from app.services.agent.subagent.limits import (
    can_spawn,
    depth_exceeded,
    make_subagent_slot,
    run_timeout_sec,
)
from app.services.agent.subagent.roles import RoleProfile, get_role_profile, role_may_spawn
from app.services.agent.subagent.snapshot import (
    CONTENT_KEY_ACTIVE_SUBAGENTS,
    CONTENT_KEY_SUBAGENTS,
    LIVE_STATUSES,
    TERMINAL_STATUSES,
    apply_reconciled_subagents_to_content_json,
    map_runs_to_first_assistant,
    reconcile_subagents_snapshot,
)
from app.services.agent.subagent.status import public_subagent_item, title_for_role

__all__ = [
    "CONTENT_KEY_ACTIVE_SUBAGENTS",
    "CONTENT_KEY_SUBAGENTS",
    "LIVE_STATUSES",
    "RoleProfile",
    "SubagentResult",
    "SubagentRunner",
    "TERMINAL_STATUSES",
    "apply_reconciled_subagents_to_content_json",
    "cap_coordinator_tool_result",
    "can_spawn",
    "depth_exceeded",
    "fold_subagent_result",
    "fold_to_parent_tool_content",
    "get_role_profile",
    "make_subagent_slot",
    "map_runs_to_first_assistant",
    "public_subagent_item",
    "reconcile_subagents_snapshot",
    "role_may_spawn",
    "run_timeout_sec",
    "title_for_role",
]


def __getattr__(name: str) -> Any:
    # Lazy: runner imports ToolExecutor and must not load during db.seed.
    if name == "SubagentRunner":
        from app.services.agent.subagent.runner import SubagentRunner

        return SubagentRunner
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
