"""Regenerate done must show images without a page reload (014)."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHAT_JS = (REPO_ROOT / "static" / "js" / "chat.js").read_text(encoding="utf-8")
MESSAGES_JS = (REPO_ROOT / "static" / "js" / "chat-messages.js").read_text(encoding="utf-8")
STREAMING_JS = (REPO_ROOT / "static" / "js" / "chat" / "streaming-controller.js").read_text(
    encoding="utf-8",
)


def _on_turn_done() -> str:
    return CHAT_JS.split("  onTurnDone(msg) {")[1].split("  async _syncFinalAssistantText", 1)[0]


def _on_ack() -> str:
    return CHAT_JS.split("  onAck(msg) {")[1].split("  async api(", 1)[0]


def _complete_generation_ui() -> str:
    return CHAT_JS.split("async _completeGenerationUi")[1].split(
        "_settleStreamElement(el)", 1
    )[0]


def _sync_assistant_images() -> str:
    return CHAT_JS.split("async _syncAssistantImagesToDom")[1].split(
        "_beginConvSwitchOverlay()", 1
    )[0]


def _start_streaming_controller() -> str:
    return STREAMING_JS.split("function startStreaming")[1].split(
        "function renderStreamTextToBubble", 1
    )[0]


def _regen_body() -> str:
    return MESSAGES_JS.split("async function runRegenerate")[1].split("\n  function ", 1)[0]


def test_on_turn_done_fast_path_includes_regenerate() -> None:
    body = _on_turn_done()
    assert "assistantMessageId && hasLiveStream" in body
    assert "!hadRegenerate" not in body
    assert "endStream: false" in body
    assert "assistantMessageId," in body or "assistantMessageId:" in body


def test_complete_generation_ui_binds_done_id_and_skips_nested_end() -> None:
    body = _complete_generation_ui()
    assert "assistantMessageId" in body
    assert "endStream" in body
    assert "_ensureStreamBoundToMessageId" in body
    assert "force:" in body
    assert "if (endStream)" in body


def test_sync_assistant_images_retries_empty_urls() -> None:
    body = _sync_assistant_images()
    assert "retries" in body
    after = _on_turn_done()
    assert "retries:" in after or "retries :" in after


def test_on_ack_regenerate_clears_awaiting_ack() -> None:
    body = _on_ack()
    regen_idx = body.index("this._regenerating")
    clear_idx = body.index("this._awaitingGenerationAck = false")
    return_idx = body.index("return;")
    assert regen_idx < clear_idx < return_idx


def test_start_streaming_expect_user_ack() -> None:
    body = _start_streaming_controller()
    assert "expectUserAck" in body
    assert "app._awaitingGenerationAck = true;" not in body
    assert "  startStreaming(opts)" in CHAT_JS


def test_run_regenerate_disables_user_ack() -> None:
    regen = _regen_body()
    assert "expectUserAck: false" in regen
    assert "startStreaming({ expectUserAck: false })" in regen

def test_sync_stream_images_passes_app_to_grid_helpers() -> None:
    """Resume/poll must not treat URL list as a DOM grid (grid.children iterable)."""
    body = MESSAGES_JS.split("function syncStreamImagesFromServer")[1].split(
        "\n  function ",
        1,
    )[0]
    assert "setGridImages(app, app.streamImagesEl, urls)" in body
    assert "appendImagesToGrid(app, app.streamImagesEl, urls)" in body
    assert "syncAssistantLayoutClasses(app, app.streamEl)" in body
    assert "setGridImages(app.streamImagesEl, urls)" not in body
    assert "appendImagesToGrid(app.streamImagesEl, urls)" not in body


def test_append_images_passes_app_to_grid_has_key() -> None:
    body = MESSAGES_JS.split("function appendImagesToGrid")[1].split("\n  function ", 1)[0]
    assert "gridHasImageKey(app, grid, resolved)" in body
