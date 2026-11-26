"""Live preview из SD WebUI endpoint progress (поле current_image).

SD может отдавать крупный кадр на каждом шаге. Перед отправкой в браузер
уменьшаем его до размера обычного UI-превью, чтобы WS не тащил оригинал.
"""

from __future__ import annotations

import base64
import binascii

from app.config import settings
from app.integrations.media_utils import make_asset_preview_bytes


def preview_data_url_from_b64(raw_b64: str | None) -> str | None:
    """Подготовить компактный WebP data-URL для live preview."""
    if not settings.sd_preview_enabled:
        return None
    if not raw_b64 or not isinstance(raw_b64, str):
        return None

    b64 = raw_b64.strip()
    if b64.startswith("data:image/"):
        header, separator, b64 = b64.partition(",")
        if not separator or ";base64" not in header:
            return None
    if not b64 or len(b64) > settings.sd_preview_max_b64_chars:
        return None

    try:
        image_bytes = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        return None

    preview_bytes = make_asset_preview_bytes(image_bytes)
    if not preview_bytes:
        return None

    preview_b64 = base64.b64encode(preview_bytes).decode("ascii")
    return f"data:image/webp;base64,{preview_b64}"
