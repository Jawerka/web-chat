"""
Состояние вызовов tools в одном ходе диалога (P1.4).

Детект точных дубликатов, общий бюджет изображений и лимиты повторов tools.
"""

from __future__ import annotations

import json
from typing import Any

from app.config import settings
from app.integrations.media_utils import parse_asset_id_from_url

SD_TOOL_NAMES = frozenset({"generate_image", "img2img", "upscale_images"})
WEB_TOOL_NAMES = frozenset({"web_search"})
IMAGE_BUDGET_TOOLS = frozenset({"generate_image", "img2img"})


def _normalize_tool_args(name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Свести эквивалентные аргументы (img2img: asset URL vs attachment_id)."""
    if name != "img2img":
        return args
    out = {k: v for k, v in args.items() if k not in ("init_image_url", "attachment_id")}
    init_ref: str | None = None
    raw_att = args.get("attachment_id")
    if raw_att:
        init_ref = str(raw_att).strip()
    else:
        init_url = args.get("init_image_url")
        if init_url:
            aid = parse_asset_id_from_url(str(init_url))
            if aid is not None:
                init_ref = str(aid)
    if init_ref:
        out["_init_ref"] = init_ref
    return out


def tool_call_signature(name: str, args: dict[str, Any]) -> str:
    """Стабильный ключ вызова для сравнения в рамках одного turn."""
    normalized = _normalize_tool_args(name, args)
    payload = json.dumps(normalized, sort_keys=True, ensure_ascii=False, default=str)
    return f"{name}:{payload}"


class ConversationToolState:
    """Учет повторов инструментов и бюджета изображений в одном ходе."""
    def __init__(self, *, max_same_tool_per_turn: int | None = None) -> None:
        self._max_same = (
            settings.max_same_tool_per_turn
            if max_same_tool_per_turn is None
            else max_same_tool_per_turn
        )
        self._signatures: set[str] = set()
        self._counts_by_name: dict[str, int] = {}
        self._reserved_images = self._completed_images = self._requested_images = 0
        self._image_budget_blocked = False

    @property
    def generated_image_count(self) -> int:
        return self._completed_images

    @property
    def requested_image_count(self) -> int:
        return self._requested_images

    def before_tool(self, name: str, args: dict[str, Any], *, cancel_event) -> int | None:
        """Проверить лимиты; для image generation вернуть зарезервированный count."""
        from app.services.turn_exceptions import ToolAntiLoopExceeded, TurnCancelled
        if cancel_event.is_set():
            raise TurnCancelled("Генерация отменена")
        sig = tool_call_signature(name, args)
        if sig in self._signatures:
            raise ToolAntiLoopExceeded(
                f"Повторный вызов {name} с теми же аргументами в одном ходе",
                kind="duplicate",
            )
        self._signatures.add(sig)

        requested_count = granted_count = None
        if name in IMAGE_BUDGET_TOOLS:
            try:
                if name == "generate_image":
                    requested_count = max(1, int(args.get("count", 1)))
                else:
                    strengths = args.get("denoising_strengths")
                    requested_count = max(1, len(strengths)) if strengths else 1
            except (TypeError, ValueError):
                requested_count = 1
            self._requested_images = max(
                self._requested_images,
                self._completed_images + self._reserved_images + requested_count,
            )
            cap = max(
                1,
                min(
                    settings.max_generated_images_per_turn,
                    settings.sd_txt2img_max_n_iter,
                ),
            )
            remaining = cap - self._completed_images - self._reserved_images
            if remaining <= 0:
                self._image_budget_blocked = True
                raise ToolAntiLoopExceeded(
                    f"Исчерпан лимит {cap} изображений за один ход",
                    kind="image_budget",
                )
            granted_count = min(requested_count, remaining)
            if granted_count < requested_count and name == "generate_image":
                self._image_budget_blocked = True
                args["count"] = granted_count
            elif granted_count < requested_count and name == "img2img":
                self._image_budget_blocked = True
                strengths = args.get("denoising_strengths")
                if isinstance(strengths, list):
                    args["denoising_strengths"] = strengths[:granted_count]

        self._counts_by_name[name] = self._counts_by_name.get(name, 0) + 1
        count = self._counts_by_name[name]
        if name in SD_TOOL_NAMES or name in WEB_TOOL_NAMES:
            max_calls = (
                max(1, settings.max_generated_images_per_turn)
                if name in IMAGE_BUDGET_TOOLS
                else self._max_same
            )
            if count > max_calls:
                raise ToolAntiLoopExceeded(
                    f"Слишком много вызовов {name} в одном ходе "
                    f"(максимум {max_calls})",
                    kind="max_same",
                )
        if granted_count is not None:
            self._reserved_images += granted_count
            return granted_count
        return None

    def settle_generate_image(self, reserved_count: int, saved_count: int) -> None:
        """Освободить неиспользованный резерв и учесть реально сохраненные кадры."""
        reserved = max(0, int(reserved_count))
        saved = max(0, min(int(saved_count), reserved))
        self._reserved_images = max(0, self._reserved_images - reserved)
        self._completed_images += saved

    def image_budget_note(self) -> str | None:
        """Короткая заметка для пользователя, если запрос выполнен не полностью."""
        requested, completed = self._requested_images, self._completed_images
        if not requested or completed >= requested:
            return None
        if self._image_budget_blocked:
            cap = min(settings.max_generated_images_per_turn, settings.sd_txt2img_max_n_iter)
            return (
                f"Готово {completed} из {requested}. Достигнут лимит {cap} "
                "изображений за ход; оставшиеся изображения не запускались."
            )
        return f"Готово {completed} из {requested}, остальные не удалось создать."
