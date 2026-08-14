"""Тесты generate_image с mock SD API."""

from __future__ import annotations

import base64
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.config import settings
from app.integrations import media_utils
from app.integrations.sd_backend import SdBackendProfile
from app.integrations.sd_tools import generate_image, img2img

MINIMAL_PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="

NEO_NEGATIVE = (
    "score 1, score 2, score 3, blurry, worst quality, low quality, "
    "bad anatomy, jpeg, jpeg artifacts, signature, watermark, censored, "
    "bar censor, logo"
)


def _classic_profile() -> SdBackendProfile:
    return SdBackendProfile(
        flavor="classic",
        version="",
        preset="other",
        checkpoint="",
        supports_reload_checkpoint=True,
    )


def _neo_anima_profile() -> SdBackendProfile:
    return SdBackendProfile(
        flavor="neo",
        version="neo",
        preset="anima",
        checkpoint="animaOfficial_preview3Base.safetensors",
        supports_reload_checkpoint=False,
    )


def _capture_txt2img(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    profile: SdBackendProfile,
    **kwargs: object,
) -> tuple[str, dict]:
    gen_dir = Path(tmp_path) / "generated"
    thumb_dir = gen_dir / "thumbs"
    gen_dir.mkdir(exist_ok=True)
    thumb_dir.mkdir(exist_ok=True)
    monkeypatch.setattr(media_utils, "GENERATED_ROOT", gen_dir)
    monkeypatch.setattr(media_utils, "GENERATED_THUMB_ROOT", thumb_dir)

    captured: dict = {}

    def fake_post(url: str, json: dict | None = None, **_kw: object) -> MagicMock:
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        resp.status_code = 200
        if json is not None and "txt2img" in str(url):
            captured.clear()
            captured.update(json)
            resp.json.return_value = {"images": [MINIMAL_PNG_B64]}
        else:
            resp.json.return_value = {"info": ""}
        return resp

    mock_session = MagicMock()
    mock_session.post.side_effect = fake_post

    with (
        patch("app.integrations.sd_tools.detect_sd_backend", return_value=profile),
        patch("app.integrations.sd_tools.get_sd_session", return_value=mock_session),
    ):
        result = generate_image("a cat", **kwargs)  # type: ignore[arg-type]
    return result, captured


def test_generate_image_saves_and_returns_url(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Mock SD txt2img → файл в generated и URL в ответе."""
    result, _payload = _capture_txt2img(
        tmp_path,
        monkeypatch,
        _classic_profile(),
        steps=22,
        width=768,
        height=768,
    )

    assert "media/generated/" in result
    assert "Генерация завершена" in result
    gen_dir = Path(tmp_path) / "generated"
    files = list(gen_dir.glob("*.png"))
    assert len(files) == 1


def test_generate_image_neo_anima_omit_uses_recipe(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Omit семплера/шагов/CFG/Shift/негатива → эталон neo+anima."""
    _result, payload = _capture_txt2img(
        tmp_path,
        monkeypatch,
        _neo_anima_profile(),
        width=768,
        height=768,
    )
    assert payload["sampler_name"] == "ER SDE"
    assert payload["scheduler"] == "Beta"
    assert payload["steps"] == 32
    assert payload["cfg_scale"] == 4
    assert payload["distilled_cfg_scale"] == 3
    assert payload["negative_prompt"] == NEO_NEGATIVE
    assert payload["override_settings"]["CLIP_stop_at_last_layers"] == 2


def test_generate_image_classic_omits_distilled_cfg(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Classic не шлёт distilled_cfg_scale."""
    _result, payload = _capture_txt2img(
        tmp_path,
        monkeypatch,
        _classic_profile(),
        width=768,
        height=768,
    )
    assert "distilled_cfg_scale" not in payload
    assert "override_settings" not in payload


def test_generate_image_explicit_euler_a_on_neo_kept(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Явный sampler_name=Euler a на neo не подменяется на ER SDE."""
    _result, payload = _capture_txt2img(
        tmp_path,
        monkeypatch,
        _neo_anima_profile(),
        sampler_name="Euler a",
        width=768,
        height=768,
    )
    assert payload["sampler_name"] == "Euler a"
    assert payload["steps"] == 32
    assert payload["distilled_cfg_scale"] == 3


def _capture_img2img(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    profile: SdBackendProfile,
    **kwargs: object,
) -> tuple[str, dict]:
    gen_dir = Path(tmp_path) / "generated"
    thumb_dir = gen_dir / "thumbs"
    gen_dir.mkdir(exist_ok=True)
    thumb_dir.mkdir(exist_ok=True)
    monkeypatch.setattr(media_utils, "GENERATED_ROOT", gen_dir)
    monkeypatch.setattr(media_utils, "GENERATED_THUMB_ROOT", thumb_dir)

    captured: dict = {}
    init_png = base64.b64decode(MINIMAL_PNG_B64)

    def fake_post(url: str, json: dict | None = None, **_kw: object) -> MagicMock:
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        resp.status_code = 200
        if json is not None and "img2img" in str(url):
            captured.clear()
            captured.update(json)
            resp.json.return_value = {
                "images": [MINIMAL_PNG_B64],
                "parameters": {},
                "info": "{}",
            }
        else:
            resp.json.return_value = {"info": ""}
        return resp

    mock_session = MagicMock()
    mock_session.post.side_effect = fake_post

    with (
        patch("app.integrations.sd_tools.detect_sd_backend", return_value=profile),
        patch("app.integrations.sd_tools.get_sd_session", return_value=mock_session),
    ):
        result = img2img(
            "edit cat",
            init_image_bytes=init_png,
            init_source_name="ref.png",
            **kwargs,  # type: ignore[arg-type]
        )
    return result, captured


def test_img2img_neo_anima_omit_uses_recipe(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Omit семплера/шагов/CFG/Shift/негатива → эталон neo+anima, init_images непустой."""
    result, payload = _capture_img2img(
        tmp_path,
        monkeypatch,
        _neo_anima_profile(),
    )
    assert payload["sampler_name"] == "ER SDE"
    assert payload["scheduler"] == "Beta"
    assert payload["steps"] == 32
    assert payload["cfg_scale"] == 4
    assert payload["distilled_cfg_scale"] == 3
    assert payload["negative_prompt"] == NEO_NEGATIVE
    assert payload["override_settings"]["CLIP_stop_at_last_layers"] == 2
    assert payload["init_images"]
    assert payload["init_images"][0]
    assert "img2img завершён" in result
    assert MINIMAL_PNG_B64 not in result


def test_img2img_empty_sampler_uses_recipe(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Пустая строка sampler/negative = omit на резолве."""
    _result, payload = _capture_img2img(
        tmp_path,
        monkeypatch,
        _neo_anima_profile(),
        sampler_name="",
        negative_prompt="",
    )
    assert payload["sampler_name"] == "ER SDE"
    assert payload["negative_prompt"] == NEO_NEGATIVE
    assert payload["distilled_cfg_scale"] == 3


def test_img2img_classic_omits_distilled_cfg(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Classic img2img не шлёт distilled_cfg_scale."""
    _result, payload = _capture_img2img(
        tmp_path,
        monkeypatch,
        _classic_profile(),
    )
    assert "distilled_cfg_scale" not in payload
    assert "override_settings" not in payload
    assert payload["init_images"]


def test_generate_image_classic_legacy_defaults(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Classic txt2img: Euler a / Simple / CFG 5 / 22 / SD_NEGATIVE_PROMPT, без distilled."""
    _result, payload = _capture_txt2img(
        tmp_path,
        monkeypatch,
        _classic_profile(),
        width=768,
        height=768,
        shift=None,
    )
    assert payload["sampler_name"] == "Euler a"
    assert payload["scheduler"] == settings.sd_schedule_type
    assert payload["cfg_scale"] == settings.sd_cfg_scale
    assert payload["steps"] == settings.sd_steps
    assert payload["negative_prompt"] == settings.sd_negative_prompt
    assert "distilled_cfg_scale" not in payload


def test_img2img_classic_legacy_defaults(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Classic img2img: Euler a / Simple / CFG 5 / 22 / SD_NEGATIVE_PROMPT, без distilled."""
    _result, payload = _capture_img2img(
        tmp_path,
        monkeypatch,
        _classic_profile(),
        shift=None,
    )
    assert payload["sampler_name"] == "Euler a"
    assert payload["scheduler"] == settings.sd_schedule_type
    assert payload["cfg_scale"] == settings.sd_cfg_scale
    assert payload["steps"] == settings.sd_steps
    assert payload["negative_prompt"] == settings.sd_negative_prompt
    assert "distilled_cfg_scale" not in payload
