"""Парсинг SD WebUI /sdapi/v1/progress."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.integrations.sd_progress import fetch_sd_progress


def test_fetch_sd_progress_active_job() -> None:
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "progress": 0.42,
        "state": {
            "sampling_step": 9,
            "sampling_steps": 22,
            "job_no": 0,
            "job_count": 1,
        },
        "textinfo": "",
        "eta_relative": 12,
    }
    mock_session = MagicMock()
    mock_session.get.return_value = mock_resp

    with patch("app.integrations.sd_progress.get_sd_session", return_value=mock_session):
        snap = fetch_sd_progress("http://sd.test:7860")

    assert snap is not None
    assert snap["active"] is True
    assert snap["percent"] == 42
    assert "9/22" in snap["detail"]


def test_fetch_sd_progress_includes_preview() -> None:
    tiny_png_b64 = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "progress": 0.2,
        "state": {"sampling_step": 2, "sampling_steps": 10, "job_count": 1},
        "current_image": tiny_png_b64,
    }
    mock_session = MagicMock()
    mock_session.get.return_value = mock_resp

    with patch("app.integrations.sd_progress.get_sd_session", return_value=mock_session):
        snap = fetch_sd_progress("http://sd.test:7860")

    assert snap is not None
    import base64
    import io

    from PIL import Image

    assert snap["preview"].startswith("data:image/webp;base64,")
    with Image.open(io.BytesIO(base64.b64decode(snap["preview"].split(",", 1)[1]))) as image:
        assert image.size == (1, 1)
        assert image.format == "WEBP"


def test_fetch_sd_progress_idle() -> None:
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "progress": 0,
        "state": {"job_count": 0},
    }
    mock_session = MagicMock()
    mock_session.get.return_value = mock_resp

    with patch("app.integrations.sd_progress.get_sd_session", return_value=mock_session):
        snap = fetch_sd_progress()

    assert snap is not None
    assert snap["active"] is False


def test_fetch_sd_progress_does_not_show_previous_frame_at_step_zero() -> None:
    response = MagicMock()
    response.json.return_value = {
        "progress": 0.4,
        "state": {"sampling_step": 0, "sampling_steps": 50, "job_count": 1},
        "current_image": "previous-task-image",
    }
    session = MagicMock()
    session.get.return_value = response
    with (
        patch("app.integrations.sd_progress.get_sd_session", return_value=session),
        patch("app.integrations.sd_progress.preview_data_url_from_b64") as decode,
    ):
        snap = fetch_sd_progress("http://sd.test:7860")
    assert snap["active"] is True
    assert "preview" not in snap
    decode.assert_not_called()


def test_fetch_sd_progress_can_skip_preview_decoding() -> None:
    response = MagicMock()
    response.json.return_value = {
        "progress": 0.4,
        "state": {"sampling_step": 4, "sampling_steps": 50, "job_count": 1},
        "current_image": "large-current-frame",
    }
    session = MagicMock()
    session.get.return_value = response
    with (
        patch("app.integrations.sd_progress.get_sd_session", return_value=session),
        patch("app.integrations.sd_progress.preview_data_url_from_b64") as decode,
    ):
        snap = fetch_sd_progress("http://sd.test:7860", include_preview=False)
    assert snap is not None
    assert snap["active"] is True
    assert "preview" not in snap
    decode.assert_not_called()
