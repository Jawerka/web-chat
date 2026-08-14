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
    Роль image: матрица SD по пресету родителя (txt2img/img2img vs полный набор
    на Default/DOC) — см. parent_preset_image_tools.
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
    """
    SD-набор роли image по tools пресета родителя.

    - только generate_image (вкладка txt2img) → без img2img;
    - только img2img (вкладка img2img) → без generate_image, с get_gallery;
    - иначе (default, DOC, оба или ни одного SD-gen) → полный IMAGE_TOOLS.
    """
    allowed = set(preset_tool_names)
    has_txt = "generate_image" in allowed
    has_img2img = "img2img" in allowed
    if has_txt and not has_img2img:
        return tuple(name for name in IMAGE_TOOLS if name != "img2img")
    if has_img2img and not has_txt:
        return tuple(name for name in IMAGE_TOOLS if name != "generate_image")
    return IMAGE_TOOLS


def max_role_tool_rounds() -> int:
    """Раунды LLM↔tools у worker."""
    return int(settings.max_subagent_tool_rounds)
