"""Подготовка user parts для vision API LLM."""

from __future__ import annotations

import uuid
from copy import deepcopy
from typing import Any

from app.integrations.media_utils import asset_llm_media_url, rewrite_image_url_for_llm


def llm_user_parts(parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Копия parts с URL для vision API (/media/asset/{id}/llm при необходимости)."""
    llm_parts = deepcopy(parts)
    for part in llm_parts:
        if part.get("type") != "image_url":
            continue
        raw_asset = part.get("asset_id")
        if raw_asset and not (part.get("image_url") or {}).get("url"):
            try:
                part["image_url"] = {
                    "url": asset_llm_media_url(uuid.UUID(str(raw_asset)), absolute=True),
                }
            except ValueError:
                pass
        elif part.get("image_url", {}).get("url"):
            part["image_url"] = dict(part["image_url"])
            part["image_url"]["url"] = rewrite_image_url_for_llm(
                part["image_url"]["url"],
            )
    return llm_parts
