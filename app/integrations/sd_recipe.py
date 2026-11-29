"""
Резолвер рецепта генерации SD по профилю WebUI (classic / neo+anima / neo+other).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from app.config import settings
from app.integrations.runtime_config import resolve_sd_webui_url
from app.integrations.sd_backend import SdBackendProfile

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SdRecipe:
    """Умолчания генерации для профиля WebUI."""

    steps: int
    sampler_name: str
    scheduler: str
    cfg_scale: float
    shift: float | None
    width: int
    height: int
    negative_prompt: str
    clip_skip: int | None


def recipe_for_profile(profile: SdBackendProfile) -> SdRecipe:
    """Базовый рецепт: classic / neo+anima / neo+other."""
    width = settings.sd_width
    height = settings.sd_height

    if profile.flavor == "classic":
        return SdRecipe(
            steps=settings.sd_steps,
            sampler_name=settings.sd_sampler,
            scheduler=settings.sd_schedule_type,
            cfg_scale=settings.sd_cfg_scale,
            shift=None,
            width=width,
            height=height,
            negative_prompt=settings.sd_negative_prompt,
            clip_skip=None,
        )

    # neo
    if profile.preset == "anima":
        return SdRecipe(
            steps=settings.sd_neo_steps,
            sampler_name=settings.sd_neo_sampler,
            scheduler=settings.sd_neo_schedule_type,
            cfg_scale=settings.sd_neo_cfg_scale,
            shift=settings.sd_neo_shift,
            width=width,
            height=height,
            negative_prompt=settings.sd_neo_negative_prompt,
            clip_skip=None,
        )

    # neo + other: shift из Neo, семплер/шаги/CFG/негатив — классика
    return SdRecipe(
        steps=settings.sd_steps,
        sampler_name=settings.sd_sampler,
        scheduler=settings.sd_schedule_type,
        cfg_scale=settings.sd_cfg_scale,
        shift=settings.sd_neo_shift,
        width=width,
        height=height,
        negative_prompt=settings.sd_negative_prompt,
        clip_skip=None,
    )


def _is_explicit_override(key: str, value: Any) -> bool:
    """True, если явное значение должно победить рецепт."""
    if value is None:
        return False
    if key == "negative_prompt":
        return isinstance(value, str) and value.strip() != ""
    if isinstance(value, str):
        return value.strip() != ""
    return True


def resolve_sd_recipe(
    profile: SdBackendProfile,
    explicit: Mapping[str, Any] | None = None,
) -> SdRecipe:
    """
    Слить явные аргументы tool с рецептом профиля.

    None и пустой negative_prompt → взять из рецепта (не «без негатива»).
    """
    base = recipe_for_profile(profile)
    if not explicit:
        return base

    updates: dict[str, Any] = {}
    field_map = (
        "steps",
        "sampler_name",
        "scheduler",
        "cfg_scale",
        "shift",
        "width",
        "height",
        "negative_prompt",
        "clip_skip",
    )
    for key in field_map:
        if key not in explicit:
            continue
        value = explicit[key]
        if _is_explicit_override(key, value):
            updates[key] = value
    return replace(base, **updates) if updates else base


def live_sd_system_suffix(profile: SdBackendProfile, recipe: SdRecipe) -> str:
    """Короткий суффикс system: Live SD: neo anima · ER SDE / Beta / CFG 4 / Shift 3 / 32."""
    flavor = profile.flavor
    preset_part = f" {profile.preset}" if flavor == "neo" else ""
    cfg = recipe.cfg_scale
    cfg_s = str(int(cfg)) if float(cfg).is_integer() else str(cfg)
    parts = [
        recipe.sampler_name,
        recipe.scheduler,
        f"CFG {cfg_s}",
    ]
    if recipe.shift is not None:
        shift = recipe.shift
        shift_s = str(int(shift)) if float(shift).is_integer() else str(shift)
        parts.append(f"Shift {shift_s}")
    parts.append(str(recipe.steps))
    return f"Live SD: {flavor}{preset_part} · {' / '.join(parts)}"


def append_live_sd_system_suffix(
    system_prompt: str,
    sd_webui_url: str | None = None,
) -> str:
    """Дописать Live SD: … к system после macros/RAG. Сбой детекта не ломает ход."""
    from app.integrations.sd_backend import detect_sd_backend

    try:
        profile = detect_sd_backend(resolve_sd_webui_url(sd_webui_url))
        recipe = recipe_for_profile(profile)
        suffix = live_sd_system_suffix(profile, recipe)
    except Exception:
        logger.debug("live SD suffix skipped", exc_info=True)
        return system_prompt
    if not suffix:
        return system_prompt
    base = (system_prompt or "").rstrip()
    return f"{base}\n\n{suffix}" if base else suffix
