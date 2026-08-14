"""Снимок субагентов в content_json и сверка с учётом (008)."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from app.db.models import Message, MessageRole, SubagentRun, SubagentRunStatus
from app.services.agent.subagent.status import public_subagent_item

CONTENT_KEY_SUBAGENTS = "subagents"
CONTENT_KEY_ACTIVE_SUBAGENTS = "active_subagents"

LIVE_STATUSES: frozenset[str] = frozenset(
    {
        SubagentRunStatus.QUEUED.value,
        SubagentRunStatus.RUNNING.value,
    }
)

TERMINAL_STATUSES: frozenset[str] = frozenset(
    {
        SubagentRunStatus.SUCCEEDED.value,
        SubagentRunStatus.FAILED.value,
        SubagentRunStatus.CANCELLED.value,
        SubagentRunStatus.REJECTED.value,
    }
)


def reconcile_subagents_snapshot(
    cache: list[dict[str, Any]] | None,
    runs: Sequence[SubagentRun],
) -> list[dict[str, Any]]:
    """
    Сверить кэш ``content_json.subagents`` с каноном ``subagent_runs`` (FR-009).

    - нет runs → пустой список (снимок игнорируется);
    - runs есть, кэш пуст → элементы из учёта;
    - ``status`` всегда из runs; id только из учёта (лишние в кэше отбрасываются);
    - ``title``/``summary`` из кэша, если непустые, иначе из учёта / ``title_for_role``;
    - в выдачу попадают только терминальные статусы (живые — в ``active_subagents``).
    """
    if not runs:
        return []

    cache_by_id: dict[str, dict[str, Any]] = {}
    if cache:
        for item in cache:
            if not isinstance(item, dict):
                continue
            rid = item.get("id")
            if rid:
                cache_by_id[str(rid)] = item

    out: list[dict[str, Any]] = []
    for run in runs:
        status = str(run.status or "")
        if status not in TERMINAL_STATUSES:
            continue
        rid = str(run.id)
        cached = cache_by_id.get(rid) or {}

        cached_title = cached.get("title")
        if isinstance(cached_title, str) and cached_title.strip():
            title: str | None = cached_title.strip()
        else:
            title = None

        cached_summary = cached.get("summary")
        if isinstance(cached_summary, str) and cached_summary.strip():
            summary: str | None = cached_summary.strip()
        else:
            summary = run.result_summary if run.result_summary is not None else ""

        out.append(
            public_subagent_item(
                run_id=run.id,
                role=run.role,
                status=status,
                depth=run.depth,
                title=title,
                summary=summary,
            )
        )
    return out


def map_runs_to_first_assistant(
    messages: Sequence[Message],
    runs_by_user: Mapping[uuid.UUID, Sequence[SubagentRun]],
) -> dict[uuid.UUID, list[SubagentRun]]:
    """
    Привязать запуски хода к первому assistant после user (data-model).

    Окно: после U до следующего ``role=user``. Сообщения ``tool`` / ``system``
    координатора пропускаются — метка только на assistant.
    """
    if not runs_by_user:
        return {}

    user_to_assistant: dict[uuid.UUID, uuid.UUID] = {}
    pending_user: uuid.UUID | None = None
    for msg in messages:
        role = msg.role
        if role == MessageRole.USER:
            pending_user = msg.id
            continue
        if pending_user is None:
            continue
        if role in (MessageRole.TOOL, MessageRole.SYSTEM):
            continue
        if role == MessageRole.ASSISTANT:
            user_to_assistant.setdefault(pending_user, msg.id)

    out: dict[uuid.UUID, list[SubagentRun]] = {}
    for user_id, user_runs in runs_by_user.items():
        assistant_id = user_to_assistant.get(user_id)
        if assistant_id is None:
            continue
        out.setdefault(assistant_id, []).extend(user_runs)
    return out


def apply_reconciled_subagents_to_content_json(
    content_json: dict[str, Any] | None,
    runs: Sequence[SubagentRun],
) -> dict[str, Any] | None:
    """Копия ``content_json`` со свёркой ``subagents`` (без мутации исходника / ORM)."""
    source: dict[str, Any] = dict(content_json) if isinstance(content_json, dict) else {}
    raw_cache = source.get(CONTENT_KEY_SUBAGENTS)
    cache = raw_cache if isinstance(raw_cache, list) else None
    reconciled = reconcile_subagents_snapshot(cache, runs)
    if reconciled:
        source[CONTENT_KEY_SUBAGENTS] = reconciled
    else:
        source.pop(CONTENT_KEY_SUBAGENTS, None)
    if not source:
        return None if not content_json else source
    return source
