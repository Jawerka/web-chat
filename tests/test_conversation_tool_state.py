"""Тесты anti-loop tools (P1.4)."""

from __future__ import annotations

import asyncio

import pytest

from app.services.conversation_tool_state import ConversationToolState, tool_call_signature
from app.services.turn_exceptions import ToolAntiLoopExceeded, TurnCancelled


def test_tool_call_signature_stable() -> None:
    a = tool_call_signature("img2img", {"prompt": "cat", "denoise": 0.5})
    b = tool_call_signature("img2img", {"denoise": 0.5, "prompt": "cat"})
    assert a == b


def test_img2img_asset_url_matches_attachment_id() -> None:
    """UUID в /media/asset/… и attachment_id — один и тот же init для anti-loop."""
    uid = "fbe2b769-1687-41b1-adab-35a8ecb073a1"
    a = tool_call_signature(
        "img2img",
        {
            "prompt": "x",
            "init_image_url": f"/media/asset/{uid}.png",
        },
    )
    b = tool_call_signature(
        "img2img",
        {
            "prompt": "x",
            "attachment_id": uid,
        },
    )
    assert a == b


def test_duplicate_args_raises() -> None:
    state = ConversationToolState(max_same_tool_per_turn=5)
    args = {"prompt": "same"}
    state.before_tool("img2img", args, cancel_event=asyncio.Event())
    with pytest.raises(ToolAntiLoopExceeded, match="Повторный вызов"):
        state.before_tool("img2img", args, cancel_event=asyncio.Event())


def test_img2img_uses_repeat_limit_not_image_budget(monkeypatch) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "max_generated_images_per_turn", 3)
    monkeypatch.setattr(settings, "sd_txt2img_max_n_iter", 3)
    state = ConversationToolState(max_same_tool_per_turn=3)
    ev = asyncio.Event()
    state.before_tool("img2img", {"n": 1}, cancel_event=ev)
    state.before_tool("img2img", {"n": 2}, cancel_event=ev)
    state.before_tool("img2img", {"n": 3}, cancel_event=ev)
    with pytest.raises(ToolAntiLoopExceeded, match="Слишком много вызовов img2img") as exc:
        state.before_tool("img2img", {"n": 4}, cancel_event=ev)
    assert exc.value.kind == "max_same"
    assert state.generated_image_count == 0
    assert state.image_budget_note() is None


def test_max_same_web_search_raises() -> None:
    state = ConversationToolState(max_same_tool_per_turn=3)
    ev = asyncio.Event()
    for i in range(3):
        state.before_tool("web_search", {"query": f"q{i}"}, cancel_event=ev)
    with pytest.raises(ToolAntiLoopExceeded, match="Слишком много вызовов web_search"):
        state.before_tool("web_search", {"query": "q4"}, cancel_event=ev)




def test_cancel_before_tool() -> None:
    state = ConversationToolState()
    ev = asyncio.Event()
    ev.set()
    with pytest.raises(TurnCancelled):
        state.before_tool("generate_image", {"prompt": "x"}, cancel_event=ev)


def test_generate_image_count_reserves_and_refunds_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "max_generated_images_per_turn", 10)
    monkeypatch.setattr(settings, "sd_txt2img_max_n_iter", 50)
    state = ConversationToolState()
    first = {"prompt": "scene", "count": 10}
    assert state.before_tool("generate_image", first, cancel_event=asyncio.Event()) == 10
    state.settle_generate_image(10, 3)
    assert state.generated_image_count == 3
    assert state.image_budget_note() == "Готово 3 из 10, остальные не удалось создать."

    retry = {"prompt": "another scene", "count": 7}
    assert state.before_tool("generate_image", retry, cancel_event=asyncio.Event()) == 7
    state.settle_generate_image(7, 7)
    assert state.generated_image_count == 10
    assert state.image_budget_note() is None


def test_generate_image_count_is_clamped_to_remaining_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "max_generated_images_per_turn", 10)
    state = ConversationToolState()
    first = {"prompt": "first", "count": 3}
    assert state.before_tool("generate_image", first, cancel_event=asyncio.Event()) == 3
    state.settle_generate_image(3, 3)

    second = {"prompt": "second", "count": 10}
    assert state.before_tool("generate_image", second, cancel_event=asyncio.Event()) == 7
    assert second["count"] == 7


def test_img2img_variants_do_not_consume_generate_image_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "max_generated_images_per_turn", 5)
    monkeypatch.setattr(settings, "sd_txt2img_max_n_iter", 50)
    state = ConversationToolState()
    generated = {"prompt": "first", "count": 3}
    assert state.before_tool("generate_image", generated, cancel_event=asyncio.Event()) == 3
    state.settle_generate_image(3, 3)

    edit = {
        "prompt": "variations",
        "denoising_strengths": [0.2, 0.3, 0.4, 0.5],
    }
    assert state.before_tool("img2img", edit, cancel_event=asyncio.Event()) is None
    assert edit["denoising_strengths"] == [0.2, 0.3, 0.4, 0.5]
    assert state.generated_image_count == 3
    assert state.image_budget_note() is None

    next_generate = {"prompt": "another scene", "count": 2}
    assert state.before_tool(
        "generate_image", next_generate, cancel_event=asyncio.Event()
    ) == 2
    state.settle_generate_image(2, 2)
    assert state.generated_image_count == 5
    assert state.image_budget_note() is None


def test_generate_image_calls_share_ten_image_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "max_generated_images_per_turn", 10)
    state = ConversationToolState()
    for index in range(10):
        reserved = state.before_tool(
            "generate_image",
            {"prompt": f"scene {index}", "count": 1},
            cancel_event=asyncio.Event(),
        )
        assert reserved == 1
        state.settle_generate_image(1, 1)

    with pytest.raises(ToolAntiLoopExceeded) as exc:
        state.before_tool(
            "generate_image",
            {"prompt": "scene 11", "count": 1},
            cancel_event=asyncio.Event(),
        )
    assert exc.value.kind == "image_budget"
    assert state.image_budget_note() == (
        "Готово 10 из 11. Достигнут лимит 10 изображений за ход; "
        "оставшиеся изображения не запускались."
    )


def test_generate_image_duplicate_args_are_still_rejected() -> None:
    state = ConversationToolState()
    args = {"prompt": "same scene", "count": 1}
    state.before_tool("generate_image", args, cancel_event=asyncio.Event())
    with pytest.raises(ToolAntiLoopExceeded) as exc:
        state.before_tool("generate_image", args, cancel_event=asyncio.Event())
    assert exc.value.kind == "duplicate"


def test_generate_image_count_is_capped_by_turn_budget() -> None:
    from app.integrations.tool_schemas import validate_tool_arguments

    assert validate_tool_arguments(
        "generate_image", {"prompt": "scene", "count": 10}
    )["count"] == 10
    with pytest.raises(ValueError, match="Некорректные аргументы generate_image"):
        validate_tool_arguments("generate_image", {"prompt": "scene", "count": 11})
