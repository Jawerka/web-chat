"""Тесты generate_image с mock SD API."""

from __future__ import annotations

import base64
import io
import json as json_lib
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
        patch(
            "app.integrations.sd_tools.sync_neo_modules_for_checkpoint",
            return_value=False,
        ),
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


def test_generate_image_uses_each_frame_seed_and_infotext(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gen_dir = tmp_path / "generated"
    thumb_dir = gen_dir / "thumbs"
    gen_dir.mkdir()
    thumb_dir.mkdir()
    monkeypatch.setattr(media_utils, "GENERATED_ROOT", gen_dir)
    monkeypatch.setattr(media_utils, "GENERATED_THUMB_ROOT", thumb_dir)
    payloads: list[dict] = []
    callbacks: list[dict[str, str | int]] = []
    frames = iter((
        (101, "Steps: 20, Seed: 101, Model: first"),
        (202, "Steps: 30, Seed: 202, Model: second"),
    ))

    def fake_post(url: str, json: dict | None = None, **_kw: object) -> MagicMock:
        response = MagicMock()
        response.raise_for_status = MagicMock()
        if "/txt2img" in url:
            assert json is not None
            payloads.append(dict(json))
            frame_seed, infotext = next(frames)
            response.json.return_value = {
                "images": [MINIMAL_PNG_B64],
                "info": json_lib.dumps({
                    "all_seeds": [frame_seed],
                    "infotexts": [infotext],
                }),
            }
        else:
            response.json.return_value = {"info": ""}
        return response

    session = MagicMock()
    session.post.side_effect = fake_post
    with (
        patch("app.integrations.sd_tools.detect_sd_backend", return_value=_classic_profile()),
        patch("app.integrations.sd_tools.get_sd_session", return_value=session),
        patch("app.integrations.sd_tools.sync_neo_modules_for_checkpoint", return_value=False),
    ):
        result = generate_image(
            "a cat",
            count=2,
            seed=10,
            on_image_saved=callbacks.append,
        )

    assert [payload["n_iter"] for payload in payloads] == [1, 1]
    assert [payload["seed"] for payload in payloads] == [10, 11]
    assert [item["seed"] for item in callbacks] == [101, 202]
    assert "Steps: 20, Seed: 101" in result
    assert "Steps: 30, Seed: 202" in result
    files = sorted(gen_dir.glob("*.png"))
    assert len(files) == 2
    from PIL import Image

    stored_parameters = []
    for path in files:
        with Image.open(io.BytesIO(path.read_bytes())) as image:
            stored_parameters.append(image.info["parameters"])
    assert any("Model: first" in text for text in stored_parameters)
    assert any("Model: second" in text for text in stored_parameters)


def test_generate_image_cancel_keeps_first_saved_frame(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gen_dir = tmp_path / "generated"
    thumb_dir = gen_dir / "thumbs"
    gen_dir.mkdir()
    thumb_dir.mkdir()
    monkeypatch.setattr(media_utils, "GENERATED_ROOT", gen_dir)
    monkeypatch.setattr(media_utils, "GENERATED_THUMB_ROOT", thumb_dir)
    requests_sent: list[str] = []
    cancelled = False

    def fake_post(url: str, json: dict | None = None, **_kw: object) -> MagicMock:
        response = MagicMock()
        response.raise_for_status = MagicMock()
        if "/txt2img" in url:
            requests_sent.append(url)
            response.json.return_value = {"images": [MINIMAL_PNG_B64]}
        else:
            response.json.return_value = {"info": ""}
        return response

    def saved(_item: dict[str, str | int | float]) -> None:
        nonlocal cancelled
        cancelled = True

    session = MagicMock()
    session.post.side_effect = fake_post
    with (
        patch("app.integrations.sd_tools.detect_sd_backend", return_value=_classic_profile()),
        patch("app.integrations.sd_tools.get_sd_session", return_value=session),
        patch("app.integrations.sd_tools.sync_neo_modules_for_checkpoint", return_value=False),
    ):
        result = generate_image(
            "a cat",
            count=3,
            on_image_saved=saved,
            cancel_check=lambda: cancelled,
        )

    assert len(requests_sent) == 1
    assert len(list(gen_dir.glob("*.png"))) == 1
    assert "Готово 1 из 3" in result


def test_img2img_denoise_variants_share_one_seed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.integrations import sd_tools

    captured_seeds: list[int] = []

    def post_once(**kwargs: object) -> tuple[list[dict[str, str | int | float]], str]:
        captured_seeds.append(int(kwargs["seed"]))
        return ([{
            "filename": f"frame-{len(captured_seeds)}.png",
            "url": f"/media/generated/frame-{len(captured_seeds)}.png",
            "seed": int(kwargs["seed"]),
        }], "")

    monkeypatch.setattr(sd_tools, "_detect_sd_profile", lambda _url: _classic_profile())
    monkeypatch.setattr(sd_tools, "sync_neo_modules_for_checkpoint", lambda *_args: False)
    monkeypatch.setattr(sd_tools, "_post_img2img_once", post_once)
    result = sd_tools.img2img(
        "edit",
        init_image_bytes=base64.b64decode(MINIMAL_PNG_B64),
        seed=8765,
        denoising_strengths=[0.3, 0.6],
    )

    assert captured_seeds == [8765, 8765]
    assert "2 изображений" in result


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
    assert "CLIP_stop_at_last_layers" not in payload.get("override_settings", {})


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
        patch(
            "app.integrations.sd_tools.sync_neo_modules_for_checkpoint",
            return_value=False,
        ),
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
    assert "CLIP_stop_at_last_layers" not in payload.get("override_settings", {})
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


def test_generate_image_syncs_modules_before_txt2img(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """При mismatch модулей sync вызывается до txt2img; после sync — повторный detect."""
    gen_dir = Path(tmp_path) / "generated"
    thumb_dir = gen_dir / "thumbs"
    gen_dir.mkdir(exist_ok=True)
    thumb_dir.mkdir(exist_ok=True)
    monkeypatch.setattr(media_utils, "GENERATED_ROOT", gen_dir)
    monkeypatch.setattr(media_utils, "GENERATED_THUMB_ROOT", thumb_dir)

    xl_profile = SdBackendProfile(
        flavor="neo",
        version="neo 2.28",
        preset="other",
        checkpoint="novaFurryXL_ilV180A.safetensors",
        supports_reload_checkpoint=False,
    )
    detect_calls = {"n": 0}

    def fake_detect(_url: str) -> SdBackendProfile:
        detect_calls["n"] += 1
        return xl_profile

    def fake_post(url: str, json: dict | None = None, **_kw: object) -> MagicMock:
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        resp.status_code = 200
        if json is not None and "txt2img" in str(url):
            resp.json.return_value = {"images": [MINIMAL_PNG_B64]}
        else:
            resp.json.return_value = {"info": ""}
        return resp

    mock_session = MagicMock()
    mock_session.post.side_effect = fake_post
    sync_mock = MagicMock(return_value=True)

    with (
        patch("app.integrations.sd_tools.detect_sd_backend", side_effect=fake_detect),
        patch("app.integrations.sd_tools.get_sd_session", return_value=mock_session),
        patch(
            "app.integrations.sd_tools.sync_neo_modules_for_checkpoint",
            sync_mock,
        ),
    ):
        generate_image("a cat", width=768, height=768)

    sync_mock.assert_called_once()
    assert detect_calls["n"] == 2


def test_format_gallery_list_empty() -> None:
    from app.integrations.sd_tools import format_gallery_list

    assert format_gallery_list([]) == "Галерея пуста."


def test_format_gallery_list_items() -> None:
    from app.integrations.sd_tools import format_gallery_list
    from app.services.gallery_service import GalleryItem

    items = [
        GalleryItem(
            id="a",
            filename="one.png",
            url="/media/generated/one.png",
            thumb_url="/media/generated/one.png",
            size_kb=12.5,
            mtime=1.0,
            source="db",
        ),
        GalleryItem(
            id="b",
            filename="two.png",
            url="/media/generated/two.png",
            thumb_url="/media/generated/two.png",
            size_kb=3.0,
            mtime=2.0,
            source="disk",
        ),
    ]
    text = format_gallery_list(items)
    assert "Галерея (2 изображений)" in text
    assert "one.png" in text
    assert "БД" in text
    assert "диск" in text
    assert "/media/generated/one.png" in text


@pytest.mark.asyncio
async def test_handle_get_gallery_uses_async_path_without_asyncio_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Chat path must await list on the running loop (no nested asyncio.run)."""
    from unittest.mock import AsyncMock, MagicMock

    from app.integrations.sd_tools import format_gallery_list
    from app.integrations.tools import handlers
    from app.services.gallery_service import GalleryItem

    item = GalleryItem(
        id="x",
        filename="shot.png",
        url="/media/asset/x",
        thumb_url="/media/asset/x",
        size_kb=1.0,
        mtime=1.0,
        source="db",
    )

    async def _fake_list(session, limit=20, **kwargs):
        assert limit == 5
        return [item]

    monkeypatch.setattr(
        "app.services.gallery_service.list_gallery_images",
        _fake_list,
    )

    class _SessCtx:
        async def __aenter__(self):
            return MagicMock()

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(
        "app.db.session.async_session_factory",
        lambda: _SessCtx(),
    )

    async def _timeout(name, coro):
        return await coro

    executor = MagicMock()
    executor._emit_tool_progress = AsyncMock()
    executor._with_tool_timeout = AsyncMock(side_effect=_timeout)
    executor._tool_timeout_result = MagicMock()

    result = await handlers.handle_get_gallery(executor, {"limit": 5})
    assert result.content == format_gallery_list([item])
    executor._emit_tool_progress.assert_awaited_once_with("get_gallery")
