"""Переопределения адресов LLM/SD из WebSocket (настройки браузера)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from app.config import settings
from app.services.prompt_macro_service import parse_macro_context_mode

_MAX_URL_LEN = 512


@dataclass(frozen=True)
class IntegrationOverrides:
    """Опциональные URL и модель с клиента."""

    llm_model: str | None = None
    llm_base_url: str | None = None
    sd_webui_url: str | None = None
    macro_context: str = "selected"
    document_rag: bool = False
    wd_tagger: bool = True


def resolve_llm_base_url(override: str | None = None) -> str:
    """Базовый URL LLM API: override или .env."""
    if override and override.strip():
        return override.strip().rstrip("/")
    return settings.llm_base_url.rstrip("/")


def resolve_sd_webui_url(override: str | None = None) -> str:
    """URL Stable Diffusion WebUI: override или .env."""
    if override and override.strip():
        return override.strip().rstrip("/")
    return settings.sd_webui_url.rstrip("/")


def parse_optional_url(raw: Any) -> str | None:
    """Нормализовать URL из WS; пустое/некорректное → None."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text or len(text) > _MAX_URL_LEN:
        return None
    try:
        parsed = urlsplit(text)
        port = parsed.port
    except ValueError:
        return None
    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or (port is not None and not 1 <= port <= 65535)
    ):
        return None
    return text.rstrip("/")


def same_origin(candidate: str | None, configured: str) -> bool:
    if not candidate:
        return True
    left = urlsplit(candidate)
    right = urlsplit(configured)
    return (
        left.scheme.lower(),
        left.hostname.lower() if left.hostname else None,
        left.port,
    ) == (
        right.scheme.lower(),
        right.hostname.lower() if right.hostname else None,
        right.port,
    )


def parse_integration_overrides(
    data: dict[str, Any],
    *,
    allow_custom_urls: bool = False,
) -> IntegrationOverrides:
    """Собрать переопределения из тела WS-сообщения."""
    from app.security.trusted_internal import register_integration_urls

    raw_model = data.get("model")
    llm_model = None
    if raw_model is not None:
        text = str(raw_model).strip()
        llm_model = text or None
    raw_rag = data.get("document_rag")
    document_rag = raw_rag is True or raw_rag in (1, "1", "true", "True")
    raw_wd = data.get("wd_tagger")
    if raw_wd is None:
        wd_tagger = True
    else:
        wd_tagger = raw_wd is True or raw_wd in (1, "1", "true", "True")
    llm_base_url = parse_optional_url(data.get("llm_base_url"))
    sd_webui_url = parse_optional_url(data.get("sd_webui_url"))
    if not allow_custom_urls:
        if not same_origin(llm_base_url, settings.llm_base_url):
            llm_base_url = None
        if not same_origin(sd_webui_url, settings.sd_webui_url):
            sd_webui_url = None
    register_integration_urls(llm_base_url, sd_webui_url)
    return IntegrationOverrides(
        llm_model=llm_model,
        llm_base_url=llm_base_url,
        sd_webui_url=sd_webui_url,
        macro_context=parse_macro_context_mode(data.get("macro_context")),
        document_rag=document_rag,
        wd_tagger=wd_tagger,
    )
