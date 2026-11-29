"""Тесты резолвера рецепта SD (classic / neo+anima / neo+other)."""

from __future__ import annotations

from app.integrations.sd_backend import SdBackendProfile
from app.integrations.sd_recipe import (
    live_sd_system_suffix,
    recipe_for_profile,
    resolve_sd_recipe,
)

NEO_NEGATIVE = (
    "score 1, score 2, score 3, blurry, worst quality, low quality, "
    "bad anatomy, jpeg, jpeg artifacts, signature, watermark, censored, "
    "bar censor, logo"
)


def _neo_anima() -> SdBackendProfile:
    return SdBackendProfile(
        flavor="neo",
        version="neo",
        preset="anima",
        checkpoint="animaOfficial_preview3Base.safetensors",
        supports_reload_checkpoint=False,
    )


def _neo_other() -> SdBackendProfile:
    return SdBackendProfile(
        flavor="neo",
        version="neo",
        preset="other",
        checkpoint="flux.safetensors",
        supports_reload_checkpoint=False,
    )


def _classic() -> SdBackendProfile:
    return SdBackendProfile(
        flavor="classic",
        version="1.0.0",
        preset="other",
        checkpoint="sdxl.safetensors",
        supports_reload_checkpoint=True,
    )


def test_neo_anima_full_recipe() -> None:
    recipe = recipe_for_profile(_neo_anima())
    assert recipe.steps == 32
    assert recipe.sampler_name == "ER SDE"
    assert recipe.scheduler == "Beta"
    assert recipe.cfg_scale == 4.0
    assert recipe.shift == 3.0
    assert recipe.clip_skip is None
    assert recipe.negative_prompt == NEO_NEGATIVE
    suffix = live_sd_system_suffix(_neo_anima(), recipe)
    assert suffix == "Live SD: neo anima · ER SDE / Beta / CFG 4 / Shift 3 / 32"


def test_neo_other_has_shift_not_er_sde() -> None:
    recipe = recipe_for_profile(_neo_other())
    assert recipe.shift == 3.0
    assert recipe.sampler_name != "ER SDE"
    assert recipe.sampler_name == "Euler a"
    assert recipe.clip_skip is None


def test_classic_shift_is_none() -> None:
    recipe = recipe_for_profile(_classic())
    assert recipe.shift is None
    assert recipe.clip_skip is None
    assert recipe.sampler_name == "Euler a"
    assert recipe.steps == 22
    assert recipe.cfg_scale == 5.0
    suffix = live_sd_system_suffix(_classic(), recipe)
    assert "Shift" not in suffix
    assert suffix.startswith("Live SD: classic ·")


def test_explicit_overrides_win() -> None:
    recipe = resolve_sd_recipe(
        _neo_anima(),
        {
            "sampler_name": "Euler a",
            "steps": 10,
            "cfg_scale": 7.5,
            "shift": 1.5,
            "negative_prompt": "custom neg",
        },
    )
    assert recipe.sampler_name == "Euler a"
    assert recipe.steps == 10
    assert recipe.cfg_scale == 7.5
    assert recipe.shift == 1.5
    assert recipe.negative_prompt == "custom neg"
    # omit fields stay from recipe
    assert recipe.scheduler == "Beta"
    assert recipe.clip_skip is None


def test_empty_negative_uses_recipe() -> None:
    recipe = resolve_sd_recipe(
        _neo_anima(),
        {"negative_prompt": "", "sampler_name": None},
    )
    assert recipe.negative_prompt == NEO_NEGATIVE
    assert recipe.sampler_name == "ER SDE"


def test_classic_shift_none_stays_none() -> None:
    recipe = resolve_sd_recipe(_classic(), {"shift": None, "negative_prompt": ""})
    assert recipe.shift is None
    assert recipe.clip_skip is None
    assert recipe.sampler_name == "Euler a"
    assert recipe.steps == 22
    assert recipe.cfg_scale == 5.0
