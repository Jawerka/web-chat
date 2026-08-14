"""Публичные подписи и снимки субагентов для WS / F5 / истории."""

from __future__ import annotations

from typing import Any
from uuid import UUID

ROLE_TITLES: dict[str, str] = {
    "image": "Генерация изображения",
    "document": "Разбор документа",
    "web": "Загрузка страницы",
    "general": "Поручение субагенту",
}


def title_for_role(role: str | None) -> str:
    """Краткий title по роли (контракт WS, без полного промпта)."""
    key = (role or "").strip().lower()
    return ROLE_TITLES.get(key, "Субагент")


def public_subagent_item(
    *,
    run_id: UUID | str,
    role: str,
    status: str,
    depth: int | None = None,
    title: str | None = None,
    stage: str | None = None,
    detail: str | None = None,
    summary: str | None = None,
) -> dict[str, Any]:
    """
    Элемент ``subagents[]`` / ``active_subagents`` (английские ключи).

    JSON-поле идентификатора — ``id`` (= ``subagent_runs.id``), не ``run_id``.
    Не копирует ``task``, ``brief``, ``trace_json``.

    Live: ``status`` ∈ queued|running; опционально ``stage``/``detail``.
    История: ``id``/``role``/``status``/``title``/``summary``/``depth``.
    """
    item: dict[str, Any] = {
        "id": str(run_id),
        "role": (role or "general").strip().lower() or "general",
        "status": status,
        "title": (title or "").strip() or title_for_role(role),
    }
    if depth is not None:
        item["depth"] = int(depth)
    if stage:
        item["stage"] = stage
    if detail:
        item["detail"] = detail
    if summary is not None:
        item["summary"] = str(summary).strip()
    return item
