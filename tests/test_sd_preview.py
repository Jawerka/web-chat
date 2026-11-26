"""SD live preview data URLs."""

from __future__ import annotations

import pytest

from app.config import settings
from app.integrations.sd_preview import preview_data_url_from_b64


def test_preview_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "sd_preview_enabled", False)
    assert preview_data_url_from_b64("abc") is None


def test_preview_rejects_invalid_image() -> None:
    assert preview_data_url_from_b64("/9j/abc") is None


def test_preview_compresses_valid_jpeg(monkeypatch) -> None:
    import base64
    import io

    from PIL import Image

    monkeypatch.setattr(settings, "sd_preview_enabled", True)
    source = io.BytesIO()
    Image.new("RGB", (2048, 1024), "red").save(source, format="JPEG")
    result = preview_data_url_from_b64(base64.b64encode(source.getvalue()).decode())
    assert result.startswith("data:image/webp;base64,")
    data = base64.b64decode(result.split(",", 1)[1])
    with Image.open(io.BytesIO(data)) as image:
        assert image.width < 2048
        assert image.width == image.height * 2
