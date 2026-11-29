"""
Синхронизация forge_additional_modules под выбранный чекпоинт (Forge Neo).

При disable_modules_auto_swap WebUI может оставить Qwen VAE на SDXL-чекпоинте
→ cyan/пустые PNG. Берём списки из слотов самого WebUI (xl / anima), файлы
на диск SD не заливаем.
"""

from __future__ import annotations

import logging
from typing import Any

import requests

from app.config import settings
from app.integrations.sd_backend import (
    SdBackendProfile,
    checkpoint_looks_like_anima,
    invalidate_sd_backend_cache,
)
from app.integrations.sd_warmup import invalidate_sd_ready_cache

logger = logging.getLogger(__name__)


def _as_module_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        s = str(item or "").strip()
        if s:
            out.append(s)
    return out


def _modules_look_like_qwen(modules: list[str]) -> bool:
    return any("qwen" in m.casefold() for m in modules)


def desired_modules_for_checkpoint(options: dict[str, Any], checkpoint: str) -> list[str] | None:
    """
    Целевой ``forge_additional_modules`` или None, если менять не нужно.

    - не-anima чекпоинт + активные qwen-модули → ``forge_additional_modules_xl`` или [];
    - anima/qwen чекпоинт без qwen в активных → ``forge_additional_modules_anima`` если есть.
    """
    active = _as_module_list(options.get("forge_additional_modules"))
    anima_ck = checkpoint_looks_like_anima(checkpoint)
    has_qwen = _modules_look_like_qwen(active)

    if not anima_ck and has_qwen:
        xl = _as_module_list(options.get("forge_additional_modules_xl"))
        return xl
    if anima_ck and not has_qwen:
        anima = _as_module_list(options.get("forge_additional_modules_anima"))
        if anima:
            return anima
    return None


def sync_neo_modules_for_checkpoint(
    session: requests.Session,
    sd_base: str,
    profile: SdBackendProfile,
) -> bool:
    """
    При flavor=neo выровнять активные модули под чекпоинт.

    Returns:
        True, если checkpoint сменился или POST options выполнен (кэш сброшен).
    """
    if profile.flavor != "neo":
        return False

    base = (sd_base or "").rstrip("/")
    if not base:
        return False

    timeout = max(30.0, float(settings.request_timeout))
    try:
        resp = session.get(f"{base}/sdapi/v1/options", timeout=timeout)
        resp.raise_for_status()
        options = resp.json()
        if not isinstance(options, dict):
            return False
    except requests.RequestException as exc:
        logger.warning("SD modules sync: options GET failed: %s", exc)
        return False

    live_checkpoint = str(options.get("sd_model_checkpoint") or "").strip()
    checkpoint = live_checkpoint or (profile.checkpoint or "").strip()
    checkpoint_changed = bool(live_checkpoint and live_checkpoint != profile.checkpoint)
    if checkpoint_changed:
        invalidate_sd_backend_cache(base)
        invalidate_sd_ready_cache(base)
    desired = desired_modules_for_checkpoint(options, checkpoint)
    if desired is None:
        return checkpoint_changed

    active = _as_module_list(options.get("forge_additional_modules"))
    if active == desired:
        return checkpoint_changed

    try:
        post = session.post(
            f"{base}/sdapi/v1/options",
            json={"forge_additional_modules": desired},
            timeout=timeout,
        )
        post.raise_for_status()
    except requests.RequestException as exc:
        logger.warning(
            "SD modules sync: options POST failed (checkpoint=%r): %s",
            checkpoint,
            exc,
        )
        return False

    invalidate_sd_backend_cache(base)
    invalidate_sd_ready_cache(base)
    logger.info(
        "SD modules sync: checkpoint=%r %d → %d module(s)",
        checkpoint,
        len(active),
        len(desired),
    )
    return True
