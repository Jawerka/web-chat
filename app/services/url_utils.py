"""Утилиты публичных URL медиа."""

from __future__ import annotations

import uuid
from typing import Any

from app.integrations.media_utils import (
    asset_llm_media_url,
    asset_media_url,
    parse_asset_id_from_url,
    rewrite_image_url_for_llm,
)


def public_url_from_image_part(part: dict[str, Any]) -> str | None:
    """Публичный URL картинки из part сообщения (не /llm)."""
    raw_asset = part.get("asset_id")
    if raw_asset:
        try:
            return asset_media_url(uuid.UUID(str(raw_asset)), absolute=True, for_llm=True)
        except ValueError:
            pass
    url = (part.get("image_url") or {}).get("url") or ""
    if not url:
        return None
    asset_id = parse_asset_id_from_url(url)
    if asset_id is not None:
        return asset_llm_media_url(asset_id, absolute=True)
    if url.startswith("/media/"):
        return rewrite_image_url_for_llm(url)
    if url.startswith("http://") or url.startswith("https://"):
        return rewrite_image_url_for_llm(url)
    return url
