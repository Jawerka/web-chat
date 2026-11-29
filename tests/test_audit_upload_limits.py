"""Границы памяти при обработке загрузок (аудит 035)."""
from unittest.mock import MagicMock, patch

import pytest

from app.config import settings
from app.integrations.upload_validation import UploadBytesValidationError, validate_image_bytes
from app.services.attachment_service import AttachmentService, UploadValidationError


@pytest.mark.asyncio
async def test_oversized_upload_is_read_with_a_bound(monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)

    class OversizedUpload:
        filename = "large.txt"
        content_type = "text/plain"

        async def read(self, size=-1):
            assert 0 < size <= 1024 * 1024 + 1, "upload must not request an unbounded read"
            return b"x" * (1024 * 1024 + 1)

    with pytest.raises(UploadValidationError) as error:
        await AttachmentService(MagicMock()).register_upload(OversizedUpload())
    assert error.value.status_code == 413


def test_oversized_image_is_rejected_before_pixel_decode(monkeypatch):
    monkeypatch.setattr(settings, "max_upload_image_pixels", 100)
    image = MagicMock()
    image.size = (1000, 1000)
    image.load.side_effect = AssertionError("oversized image must not be decoded")
    with patch("app.integrations.upload_validation.Image.open") as open_image:
        open_image.return_value.__enter__.return_value = image
        with pytest.raises(UploadBytesValidationError, match="превышает лимит"):
            validate_image_bytes(b"\x89PNG\r\n\x1a\nfixture", "image/png")
    image.load.assert_not_called()
