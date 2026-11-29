"""Тесты синхронизации forge_additional_modules под чекпоинт."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.integrations.sd_backend import SdBackendProfile
from app.integrations.sd_modules_sync import (
    desired_modules_for_checkpoint,
    sync_neo_modules_for_checkpoint,
)

QWEN_VAE = r"D:\AI\models\VAE\qwen_image_vae.safetensors"
QWEN_TE = r"D:\AI\models\text_encoder\qwen_3_06b_base.safetensors"
SDXL_VAE = r"D:\AI\models\VAE\sdxl_vae.safetensors"


def test_desired_xl_when_qwen_modules_on_furry_checkpoint() -> None:
    options = {
        "forge_additional_modules": [QWEN_VAE, QWEN_TE],
        "forge_additional_modules_xl": [SDXL_VAE],
        "forge_additional_modules_anima": [QWEN_VAE, QWEN_TE],
    }
    assert desired_modules_for_checkpoint(
        options,
        "novaFurryXL_ilV180A.safetensors",
    ) == [SDXL_VAE]


def test_desired_empty_xl_slot_clears_qwen() -> None:
    options = {
        "forge_additional_modules": [QWEN_VAE],
        "forge_additional_modules_xl": [],
    }
    assert desired_modules_for_checkpoint(options, "sdxl.safetensors") == []


def test_desired_anima_when_checkpoint_anima_without_qwen() -> None:
    options = {
        "forge_additional_modules": [SDXL_VAE],
        "forge_additional_modules_anima": [QWEN_VAE, QWEN_TE],
        "forge_additional_modules_xl": [SDXL_VAE],
    }
    assert desired_modules_for_checkpoint(
        options,
        "animaOfficial_preview3Base.safetensors",
    ) == [QWEN_VAE, QWEN_TE]


def test_desired_none_when_already_matched() -> None:
    options = {
        "forge_additional_modules": [SDXL_VAE],
        "forge_additional_modules_xl": [SDXL_VAE],
    }
    assert desired_modules_for_checkpoint(options, "novaFurryXL.safetensors") is None


def test_sync_posts_xl_modules_and_invalidates() -> None:
    profile = SdBackendProfile(
        flavor="neo",
        version="neo 2.28",
        preset="other",
        checkpoint="novaFurryXL_ilV180A.safetensors",
        supports_reload_checkpoint=False,
    )
    get_resp = MagicMock()
    get_resp.raise_for_status = MagicMock()
    get_resp.json.return_value = {
        "sd_model_checkpoint": profile.checkpoint,
        "forge_additional_modules": [QWEN_VAE, QWEN_TE],
        "forge_additional_modules_xl": [SDXL_VAE],
        "forge_additional_modules_anima": [QWEN_VAE, QWEN_TE],
    }
    post_resp = MagicMock()
    post_resp.raise_for_status = MagicMock()
    session = MagicMock()
    session.get.return_value = get_resp
    session.post.return_value = post_resp

    with (
        patch("app.integrations.sd_modules_sync.invalidate_sd_backend_cache") as inv_b,
        patch("app.integrations.sd_modules_sync.invalidate_sd_ready_cache") as inv_r,
    ):
        changed = sync_neo_modules_for_checkpoint(
            session,
            "http://192.168.88.52:7860",
            profile,
        )

    assert changed is True
    session.post.assert_called_once()
    args, kwargs = session.post.call_args
    assert args[0].endswith("/sdapi/v1/options")
    assert kwargs["json"] == {"forge_additional_modules": [SDXL_VAE]}
    inv_b.assert_called_once()
    inv_r.assert_called_once()


def test_sync_skips_classic() -> None:
    profile = SdBackendProfile(
        flavor="classic",
        version="",
        preset="other",
        checkpoint="x",
        supports_reload_checkpoint=True,
    )
    session = MagicMock()
    assert sync_neo_modules_for_checkpoint(session, "http://x", profile) is False
    session.get.assert_not_called()


def test_novafurry_am_preserves_qwen_modules() -> None:
    options = {
        "forge_additional_modules": [QWEN_VAE, QWEN_TE],
        "forge_additional_modules_xl": [SDXL_VAE],
        "forge_additional_modules_anima": [QWEN_VAE, QWEN_TE],
    }
    assert desired_modules_for_checkpoint(options, "NovaFurryAMV60.safetensors") is None
    assert desired_modules_for_checkpoint(options, "novaFurryAM_v5529B.safetensors") is None


def test_stale_profile_cannot_replace_modules_for_current_checkpoint() -> None:
    profile = SdBackendProfile(
        flavor="neo", version="neo 2.28", preset="other",
        checkpoint="novaFurryXL_ilV180A.safetensors", supports_reload_checkpoint=False,
    )
    session = MagicMock()
    session.get.return_value.json.return_value = {
        "sd_model_checkpoint": "NovaFurryAMV60.safetensors",
        "forge_additional_modules": [QWEN_VAE, QWEN_TE],
        "forge_additional_modules_xl": [SDXL_VAE],
    }
    with patch("app.integrations.sd_modules_sync.invalidate_sd_backend_cache"):
        refresh = sync_neo_modules_for_checkpoint(session, "http://sd.test", profile)
    assert refresh is True
    session.post.assert_not_called()
