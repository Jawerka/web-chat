"""
Детект профиля SD WebUI: Forge Neo vs классика.

Кэш в памяти процесса (TTL 45 с). Никогда не вызывает GET /sdapi/v1/cmd-flags.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Literal

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

CACHE_TTL_SEC = 45.0

Flavor = Literal["neo", "classic"]
Preset = Literal["anima", "other"]


@dataclass(frozen=True)
class SdBackendProfile:
    """Профиль живого WebUI на данном base_url."""

    flavor: Flavor
    version: str
    preset: Preset
    checkpoint: str
    supports_reload_checkpoint: bool


# normalized_url → (profile, expires_monotonic)
_cache: dict[str, tuple[SdBackendProfile, float]] = {}


def _normalize_url(base_url: str) -> str:
    return (base_url or "").rstrip("/")


def _auth() -> tuple[str, str] | None:
    user = (settings.sd_auth_user or "").strip()
    password = (settings.sd_auth_pass or "").strip()
    if user and password:
        return (user, password)
    return None


def invalidate_sd_backend_cache(base_url: str | None = None) -> None:
    """Сбросить кэш профиля (ошибка генерации/прогрева или смена URL)."""
    if base_url is None:
        _cache.clear()
        return
    _cache.pop(_normalize_url(base_url), None)


def checkpoint_looks_like_anima(checkpoint: str) -> bool:
    """Имена Anima/Qwen и семейство NovaFurryAM (не NovaFurryXL)."""
    ck = (checkpoint or "").casefold()
    compact = ck.replace("_", "").replace("-", "").replace(" ", "")
    return "anima" in ck or "qwen" in ck or "novafurryam" in compact


def _resolve_preset(
    flavor: Flavor,
    *,
    forge_preset: str,
    checkpoint: str,
) -> Preset:
    """
    Пресет anima только по имени чекпоинта.

    Устаревший ``forge_preset=anima`` при SDXL/XL-чекпоинте (novaFurry и т.п.)
    не побеждает — иначе ER SDE/Shift и чужие Qwen-модули ломают decode.
    ``forge_preset`` оставлен в сигнатуре для совместимости вызовов.
    """
    _ = forge_preset
    if flavor != "neo":
        return "other"
    if checkpoint_looks_like_anima(checkpoint):
        return "anima"
    return "other"


def _parse_sysinfo_version(data: Any) -> str:
    if not isinstance(data, dict):
        return ""
    raw = data.get("Version")
    if raw is None:
        raw = data.get("version")
    return str(raw or "").strip()


def _version_looks_like_neo(version: str) -> bool:
    """Контракт: Version ≈ neo (без регистра). Совпадает «neo» и «neo 2.28»."""
    first = (version or "").strip().casefold().split(None, 1)
    return bool(first) and first[0] == "neo"


def _options_checkpoint_preset(options: dict[str, Any]) -> tuple[str, str]:
    checkpoint = str(options.get("sd_model_checkpoint") or "").strip()
    forge_preset = str(options.get("forge_preset") or "").strip()
    return checkpoint, forge_preset


def _build_profile(
    *,
    flavor: Flavor,
    version: str,
    checkpoint: str,
    forge_preset: str,
) -> SdBackendProfile:
    preset = _resolve_preset(flavor, forge_preset=forge_preset, checkpoint=checkpoint)
    return SdBackendProfile(
        flavor=flavor,
        version=version,
        preset=preset,
        checkpoint=checkpoint,
        supports_reload_checkpoint=(flavor != "neo"),
    )


def _detect_flavor_sync(
    client: httpx.Client,
    base: str,
    auth: tuple[str, str] | None,
) -> tuple[Flavor, str]:
    """Вернуть (flavor, version) по порядку из contracts/sd-forge-neo.md."""
    forced = (settings.sd_webui_flavor or "auto").strip().casefold()
    if forced in ("neo", "classic"):
        version = ""
        try:
            resp = client.get(f"{base}/internal/sysinfo", auth=auth)
            if resp.status_code == 200:
                version = _parse_sysinfo_version(resp.json())
        except httpx.HTTPError:
            pass
        if not version and forced == "neo":
            version = "neo"
        return forced, version  # type: ignore[return-value]

    # (2) sysinfo Version ≈ neo
    try:
        resp = client.get(f"{base}/internal/sysinfo", auth=auth)
        if resp.status_code == 200:
            version = _parse_sysinfo_version(resp.json())
            if _version_looks_like_neo(version):
                return "neo", version
            if version:
                return "classic", version
    except httpx.HTTPError:
        pass

    # (3) sd-modules OK + reload-checkpoint 404 → neo
    try:
        modules = client.get(f"{base}/sdapi/v1/sd-modules", auth=auth)
        if modules.status_code == 200:
            reload = client.post(f"{base}/sdapi/v1/reload-checkpoint", auth=auth)
            if reload.status_code == 404:
                return "neo", ""
    except httpx.HTTPError:
        pass

    # (4) classic
    return "classic", ""


async def _detect_flavor_async(
    client: httpx.AsyncClient,
    base: str,
    auth: tuple[str, str] | None,
) -> tuple[Flavor, str]:
    forced = (settings.sd_webui_flavor or "auto").strip().casefold()
    if forced in ("neo", "classic"):
        version = ""
        try:
            resp = await client.get(f"{base}/internal/sysinfo", auth=auth)
            if resp.status_code == 200:
                version = _parse_sysinfo_version(resp.json())
        except httpx.HTTPError:
            pass
        if not version and forced == "neo":
            version = "neo"
        return forced, version  # type: ignore[return-value]

    try:
        resp = await client.get(f"{base}/internal/sysinfo", auth=auth)
        if resp.status_code == 200:
            version = _parse_sysinfo_version(resp.json())
            if _version_looks_like_neo(version):
                return "neo", version
            if version:
                return "classic", version
    except httpx.HTTPError:
        pass

    try:
        modules = await client.get(f"{base}/sdapi/v1/sd-modules", auth=auth)
        if modules.status_code == 200:
            reload = await client.post(f"{base}/sdapi/v1/reload-checkpoint", auth=auth)
            if reload.status_code == 404:
                return "neo", ""
    except httpx.HTTPError:
        pass

    return "classic", ""


def _fetch_options_sync(
    client: httpx.Client,
    base: str,
    auth: tuple[str, str] | None,
) -> dict[str, Any]:
    try:
        resp = client.get(f"{base}/sdapi/v1/options", auth=auth)
        if resp.status_code == 200:
            data = resp.json()
            return data if isinstance(data, dict) else {}
    except httpx.HTTPError as exc:
        logger.debug("SD options unavailable: %s", exc)
    return {}


async def _fetch_options_async(
    client: httpx.AsyncClient,
    base: str,
    auth: tuple[str, str] | None,
) -> dict[str, Any]:
    try:
        resp = await client.get(f"{base}/sdapi/v1/options", auth=auth)
        if resp.status_code == 200:
            data = resp.json()
            return data if isinstance(data, dict) else {}
    except httpx.HTTPError as exc:
        logger.debug("SD options unavailable: %s", exc)
    return {}


def detect_sd_backend(base_url: str) -> SdBackendProfile:
    """Синхронный детект профиля WebUI (txt2img/img2img путь)."""
    key = _normalize_url(base_url)
    now = time.monotonic()
    cached = _cache.get(key)
    if cached is not None:
        profile, expires = cached
        if now < expires:
            return profile
        _cache.pop(key, None)

    auth = _auth()
    with httpx.Client(timeout=httpx.Timeout(15.0)) as client:
        flavor, version = _detect_flavor_sync(client, key, auth)
        options = _fetch_options_sync(client, key, auth)
        checkpoint, forge_preset = _options_checkpoint_preset(options)
        profile = _build_profile(
            flavor=flavor,
            version=version,
            checkpoint=checkpoint,
            forge_preset=forge_preset,
        )

    _cache[key] = (profile, now + CACHE_TTL_SEC)
    return profile


async def detect_sd_backend_async(base_url: str) -> SdBackendProfile:
    """Async-детект для health/warmup."""
    key = _normalize_url(base_url)
    now = time.monotonic()
    cached = _cache.get(key)
    if cached is not None:
        profile, expires = cached
        if now < expires:
            return profile
        _cache.pop(key, None)

    auth = _auth()
    async with httpx.AsyncClient(timeout=httpx.Timeout(15.0)) as client:
        flavor, version = await _detect_flavor_async(client, key, auth)
        options = await _fetch_options_async(client, key, auth)
        checkpoint, forge_preset = _options_checkpoint_preset(options)
        profile = _build_profile(
            flavor=flavor,
            version=version,
            checkpoint=checkpoint,
            forge_preset=forge_preset,
        )

    _cache[key] = (profile, now + CACHE_TTL_SEC)
    return profile
