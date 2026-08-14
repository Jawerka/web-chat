"""Фильтрация tools по slug пресета."""

from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import patch

import pytest

from app.integrations.sd_recipe import SdRecipe
from app.integrations.tool_definitions import (
    PRESET_TOOL_NAMES,
    TOOL_DEFINITIONS,
    tools_for_preset_slug,
)


@pytest.fixture(autouse=True)
def _no_live_sd_detect() -> Iterator[None]:
    """tools_for_preset_slug не должен ходить на живой WebUI."""
    with patch(
        "app.integrations.sd_backend.detect_sd_backend",
        side_effect=RuntimeError("no live sd in tests"),
    ):
        yield


@pytest.mark.parametrize("slug", sorted(PRESET_TOOL_NAMES))
def test_every_preset_includes_spawn_subagent(slug: str) -> None:
    assert "spawn_subagent" in PRESET_TOOL_NAMES[slug]
    names = {t["function"]["name"] for t in tools_for_preset_slug(slug)}
    assert "spawn_subagent" in names


def test_image_gen_preset_excludes_img2img() -> None:
    names = {t["function"]["name"] for t in tools_for_preset_slug("image_gen")}
    assert "generate_image" in names
    assert "img2img" not in names
    assert "spawn_subagent" in names


def test_img2img_preset_excludes_generate_image() -> None:
    names = {t["function"]["name"] for t in tools_for_preset_slug("img2img")}
    assert "img2img" in names
    assert "generate_image" not in names
    assert "get_gallery" not in names
    assert "spawn_subagent" in names


def test_default_preset_file_tools_without_sd() -> None:
    names = {t["function"]["name"] for t in tools_for_preset_slug("default")}
    assert "extract_text" in names
    assert "get_gallery" in names
    assert "web_search" in names
    assert "spawn_subagent" in names
    assert "fetch_url" not in names
    assert "generate_image" not in names
    assert "img2img" not in names
    assert "upscale_images" not in names


def test_image_presets_exclude_web_search() -> None:
    for slug in ("image_gen", "img2img", "document_analysis"):
        names = {t["function"]["name"] for t in tools_for_preset_slug(slug)}
        assert "web_search" not in names
        assert "web_search" not in PRESET_TOOL_NAMES[slug]


def test_document_analysis_preset_includes_spawn_subagent() -> None:
    names = {t["function"]["name"] for t in tools_for_preset_slug("document_analysis")}
    assert "extract_text" in names
    assert "spawn_subagent" in names
    assert "generate_image" not in names
    assert "img2img" not in names


def test_unknown_slug_gets_all_tools() -> None:
    names = {t["function"]["name"] for t in tools_for_preset_slug(None)}
    assert "generate_image" in names
    assert "extract_text" in names
    assert "spawn_subagent" in names


def test_img2img_schema_omits_hardcoded_euler() -> None:
    img = next(t for t in TOOL_DEFINITIONS if t["function"]["name"] == "img2img")
    props = img["function"]["parameters"]["properties"]
    assert "shift" in props
    assert "default" not in props["steps"]
    assert "default" not in props["cfg_scale"]
    assert "default" not in props["sampler_name"]
    assert props["sampler_name"].get("default") != "Euler a"


def test_img2img_preset_gets_recipe_defaults() -> None:
    recipe = SdRecipe(
        steps=32,
        sampler_name="ER SDE",
        scheduler="Beta",
        cfg_scale=4.0,
        shift=3.0,
        width=1024,
        height=1024,
        negative_prompt="neg",
        clip_skip=2,
    )
    tools = tools_for_preset_slug("img2img", recipe=recipe)
    img = next(t for t in tools if t["function"]["name"] == "img2img")
    props = img["function"]["parameters"]["properties"]
    assert props["steps"]["default"] == 32
    assert props["sampler_name"]["default"] == "ER SDE"
    assert props["scheduler"]["default"] == "Beta"
    assert props["cfg_scale"]["default"] == 4.0
    assert props["shift"]["default"] == 3.0
    assert props["negative_prompt"]["default"] == "neg"
    global_img = next(t for t in TOOL_DEFINITIONS if t["function"]["name"] == "img2img")
    assert "default" not in global_img["function"]["parameters"]["properties"]["steps"]
