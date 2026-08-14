"""Профили ролей субагента и наборы tools."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import settings
from app.services.agent.subagent.limits import can_spawn
from app.services.agent.subagent.prompts import role_system_prompt

KNOWN_ROLES: frozenset[str] = frozenset({"image", "document", "web", "general"})

IMAGE_TOOLS: tuple[str, ...] = (
    "generate_image",
    "img2img",
    "upscale_images",
    "get_gallery",
)
DOCUMENT_TOOLS: tuple[str, ...] = ("extract_text", "search_conversation_documents")
WEB_TOOLS_BASE: tuple[str, ...] = ("fetch_url",)
GENERAL_TOOLS_BASE: tuple[str, ...] = ("extract_text", "fetch_url")


def web_role_tools() -> tuple[str, ...]:
    """web: fetch_url; web_search только при заданном WEB_SEARCH_URL."""
    if (settings.web_search_url or "").strip():
        return WEB_TOOLS_BASE + ("web_search",)
    return WEB_TOOLS_BASE


# Обратная совместимость для импортов: базовый набор без условного search.
WEB_TOOLS: tuple[str, ...] = WEB_TOOLS_BASE


@dataclass(frozen=True)
class RoleProfile:
    """Роль worker: промпт, tools, право spawn."""

    name: str
    system_prompt: str
    tool_names: tuple[str, ...]
    may_spawn: bool


def get_role_profile(
    role: str,
    *,
    depth: int = 1,
    parent_tool_names: tuple[str, ...] | list[str] | None = None,
) -> RoleProfile:
    """
    Профиль роли для runner.

    Неизвестная роль — ValueError (handler вернёт rejected).
    spawn_subagent только у general при depth < MAX_SUBAGENT_DEPTH
    (координатор=0, worker=1 может spawn, specialist=2 — нет).
    Роль image: SD-tools пересекаются с пресетом родителя (txt2img vs img2img).
    parent_tool_names=None — полный IMAGE_TOOLS (пресет неизвестен).
    """
    key = (role or "").strip().lower()
    if key not in KNOWN_ROLES:
        raise ValueError(f"unknown_subagent_role:{role}")

    may_spawn = role_may_spawn(key, depth=depth)
    if key == "image":
        tools = (
            parent_preset_image_tools(parent_tool_names)
            if parent_tool_names is not None
            else IMAGE_TOOLS
        )
    elif key == "document":
        tools = DOCUMENT_TOOLS
    elif key == "web":
        tools = web_role_tools()
    else:
        tools = GENERAL_TOOLS_BASE + (("spawn_subagent",) if may_spawn else ())

    return RoleProfile(
        name=key,
        system_prompt=role_system_prompt(key),
        tool_names=tools,
        may_spawn=may_spawn,
    )


def role_may_spawn(role: str, *, depth: int) -> bool:
    """general получает spawn_subagent, пока его глубина строго меньше max."""
    return (role or "").strip().lower() == "general" and can_spawn(depth)


def parent_preset_image_tools(preset_tool_names: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    """SD-подмножество роли image по tools пресета родителя (txt2img vs img2img)."""
    allowed = set(preset_tool_names)
    return tuple(name for name in IMAGE_TOOLS if name in allowed)


def max_role_tool_rounds() -> int:
    """Раунды LLM↔tools у worker."""
    return int(settings.max_subagent_tool_rounds)
