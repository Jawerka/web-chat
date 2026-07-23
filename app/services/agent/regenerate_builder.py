"""Сборка user-сообщения для regenerate."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Preset
from app.services.agent.llm_user_parts import llm_user_parts
from app.services.message_builder import (
    append_img2img_init_hints,
    build_img2img_init_hint_text,
    build_user_content,
    filter_unreachable_image_parts,
    refresh_user_parts_for_regenerate,
)
from app.services.prompt_macro_service import expand_macro_text, expand_parts_for_llm


async def _prepare_regenerate_parts(
    session: AsyncSession,
    *,
    llm_user_text: str | None,
    user_parts: list[dict[str, Any]] | str,
    user_attachments: list[Any],
    preset: Preset | None,
    alias_to_body: dict[str, str],
    fallback_text: str,
) -> list[dict[str, Any]] | None:
    """Собрать parts для regenerate; None если нужен plain text."""
    if llm_user_text:
        regen_parts = build_user_content(llm_user_text, user_attachments)
    elif isinstance(user_parts, list):
        regen_parts = refresh_user_parts_for_regenerate(
            user_parts,
            user_attachments,
            fallback_text=fallback_text,
        )
    else:
        return None

    regen_parts = expand_parts_for_llm(regen_parts, alias_to_body)
    if preset and preset.slug == "img2img":
        regen_parts = append_img2img_init_hints(
            regen_parts,
            user_attachments,
            image_parts=regen_parts,
        )
    return await filter_unreachable_image_parts(session, regen_parts)


async def build_regenerate_user_message(
    session: AsyncSession,
    *,
    llm_user_text: str | None,
    user_parts: list[dict[str, Any]] | str,
    user_attachments: list[Any],
    preset: Preset | None,
    alias_to_body: dict[str, str],
    fallback_text: str = "",
) -> dict[str, Any]:
    """Собрать user-сообщение для regenerate (единая логика всех веток)."""
    regen_parts = await _prepare_regenerate_parts(
        session,
        llm_user_text=llm_user_text,
        user_parts=user_parts,
        user_attachments=user_attachments,
        preset=preset,
        alias_to_body=alias_to_body,
        fallback_text=fallback_text,
    )
    if regen_parts is not None:
        return {
            "role": "user",
            "content": llm_user_parts(regen_parts),
        }

    regen_text = expand_macro_text(str(user_parts), alias_to_body)
    if preset and preset.slug == "img2img":
        hint = build_img2img_init_hint_text(user_attachments, None)
        if hint:
            regen_text = f"{regen_text}\n\n{hint}" if regen_text else hint
    return {
        "role": "user",
        "content": regen_text,
    }
