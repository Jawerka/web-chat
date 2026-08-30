"""012-hidden-turn-cancel: JS file contracts + TurnCancelled units (no Selenium, no live LLM/SD)."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.integrations.tool_executor import ToolExecutor
from app.services.agent.tool_call_handler import execute_single_tool_call
from app.services.job_queue import JobCancelled
from app.services.turn_exceptions import TurnCancelled

REPO_ROOT = Path(__file__).resolve().parents[1]
CHAT_JS = (REPO_ROOT / "static" / "js" / "chat.js").read_text(encoding="utf-8")
STREAM_JS = (REPO_ROOT / "static" / "js" / "chat" / "streaming-controller.js").read_text(
    encoding="utf-8",
)
MESSAGES_JS = (REPO_ROOT / "static" / "js" / "chat-messages.js").read_text(encoding="utf-8")
TOOL_EXECUTOR_PY = (REPO_ROOT / "app" / "integrations" / "tool_executor.py").read_text(
    encoding="utf-8",
)
HANDLER_PY = (REPO_ROOT / "app" / "services" / "agent" / "tool_call_handler.py").read_text(
    encoding="utf-8",
)
RUNNER_PY = (REPO_ROOT / "app" / "services" / "agent" / "subagent" / "runner.py").read_text(
    encoding="utf-8",
)

MINIMAL_PNG = __import__("base64").b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _fn_body(src: str, start: str, end: str) -> str:
    assert start in src, f"missing start marker: {start}"
    chunk = src.split(start, 1)[1]
    assert end in chunk, f"missing end marker after {start}: {end}"
    return chunk.split(end, 1)[0]


def test_start_streaming_bumps_epoch_and_awaits_ack() -> None:
    fn = _fn_body(STREAM_JS, "function startStreaming(app) {", "function renderStreamTextToBubble")
    assert "_generationSyncEpoch" in fn
    assert "_awaitingGenerationAck = true" in fn


def test_sync_idle_complete_skips_unacked_or_stale_epoch() -> None:
    fn = _fn_body(
        CHAT_JS,
        "async _syncActiveConversationFromServer() {",
        "_highlightMessage(messageId) {",
    )
    assert "_shouldSkipIdleGenerationComplete" in fn
    assert "_completeGenerationUi" in fn
    skip_idx = fn.index("_shouldSkipIdleGenerationComplete")
    complete_idx = fn.index("_completeGenerationUi")
    assert skip_idx < complete_idx
    helper = CHAT_JS.split("_shouldSkipIdleGenerationComplete(epochAtStart)")[1]
    helper_body = helper.split("\n  _", 1)[0]
    assert "_generationSyncEpoch" in helper_body
    unacked = CHAT_JS.split("_hasUnackedOptimisticSend()")[1].split("\n  _", 1)[0]
    assert "_awaitingGenerationAck" in unacked
    assert "_pendingSendAttempt" in unacked
    assert "data-pending-send" in unacked


def test_reconnect_sync_only_on_open() -> None:
    on_open = _fn_body(CHAT_JS, "onOpen: () => {", "onClose: () => {")
    assert "_syncAfterReconnect" in on_open
    on_reconnecting = _fn_body(
        CHAT_JS,
        "onReconnecting: (delay, attempt, maxAttempts) => {",
        "onReconnectExhausted:",
    )
    assert "_syncAfterReconnect" not in on_reconnecting
    reconnect = _fn_body(CHAT_JS, "async _syncAfterReconnect() {", "onAck(msg) {")
    assert "_shouldSkipIdleGenerationComplete" in reconnect


def test_force_load_restores_pending_send_after_replace() -> None:
    fn = _fn_body(MESSAGES_JS, "async function load(app, opts = {}) {", "function appendFromDb(")
    assert "replaceChildren" in fn
    replace_idx = fn.index("replaceChildren")
    after = fn[replace_idx:]
    assert "_restoreUnackedOptimisticRows" in after
    helper = MESSAGES_JS.split("function _restoreUnackedOptimisticRows")[1]
    helper = helper.split("\n  function ", 1)[0]
    assert "pendingSendRows" in helper
    assert "appendChild" in helper
    assert "_awaitingGenerationAck" in helper or "_pendingSendAttempt" in helper


def test_ack_clears_awaiting_generation_ack() -> None:
    fn = _fn_body(CHAT_JS, "onAck(msg) {", "async api(path, options = {}) {")
    assert "_awaitingGenerationAck = false" in fn


def test_end_streaming_clears_awaiting_generation_ack() -> None:
    fn = _fn_body(CHAT_JS, "endStreaming() {", "_getScrollPositionEntry(convId) {")
    assert "_awaitingGenerationAck = false" in fn


def test_tool_executor_jobcancelled_raises_turn_cancelled() -> None:
    assert "raise TurnCancelled" in TOOL_EXECUTOR_PY
    assert re.search(
        r"except JobCancelled:\s*\n(?:.*\n){0,3}\s*raise TurnCancelled",
        TOOL_EXECUTOR_PY,
    )
    sd = TOOL_EXECUTOR_PY.split("async def _run_sd_image_tool")[1]
    sd_body = sd.split("\n    async def ", 1)[0]
    assert "return ToolResult(\n                content=\"Генерация отменена\"" not in sd_body
    assert "TurnCancelled" in sd_body


def test_tool_handlers_reraises_turn_cancelled() -> None:
    handler_run = HANDLER_PY.split("async def execute_single_tool_call")[1].split(
        "async def apply_tool_result_to_ctx",
        1,
    )[0]
    assert "except TurnCancelled:" in handler_run
    assert "raise" in handler_run.split("except TurnCancelled:")[1].split("except")[0]
    worker = RUNNER_PY.split("result = await worker_executor.run", 1)[1][:1200]
    assert "except TurnCancelled:" in worker
    assert "raise" in worker.split("except TurnCancelled:")[1].split("except")[0]


@pytest.mark.asyncio
async def test_run_img2img_streaming_raises_turn_cancelled() -> None:
    import uuid

    executor = ToolExecutor(
        cancel_event=asyncio.Event(),
        conversation_id=uuid.uuid4(),
        emit_image=AsyncMock(),
        emit_progress=AsyncMock(),
    )

    async def fake_run_sync(*args: object, **kwargs: object) -> str:
        raise JobCancelled()

    with patch(
        "app.integrations.tool_executor.heavy_job_queue.run_sync",
        side_effect=fake_run_sync,
    ):
        with pytest.raises(TurnCancelled, match="Генерация отменена"):
            await executor._run_img2img_streaming(
                {
                    "prompt": "test",
                    "init_image_bytes": MINIMAL_PNG,
                    "init_source_name": "ref.png",
                },
            )


@pytest.mark.asyncio
async def test_run_sd_image_tool_raises_turn_cancelled() -> None:
    executor = ToolExecutor(cancel_event=asyncio.Event())

    async def fake_run_sync(*args: object, **kwargs: object) -> str:
        raise JobCancelled()

    with patch(
        "app.integrations.tool_executor.heavy_job_queue.run_sync",
        side_effect=fake_run_sync,
    ):
        with pytest.raises(TurnCancelled, match="Генерация отменена"):
            await executor._run_sd_image_tool(lambda **_kwargs: "ok", {}, "generate_image")


@pytest.mark.asyncio
async def test_execute_single_tool_call_reraises_turn_cancelled() -> None:
    ctx = MagicMock()
    ctx.stream_draft = AsyncMock()
    ctx.emit = AsyncMock()
    turn_executor = MagicMock()
    turn_executor.run = AsyncMock(side_effect=TurnCancelled("Генерация отменена"))
    with pytest.raises(TurnCancelled, match="Генерация отменена"):
        await execute_single_tool_call(
            ctx=ctx,
            tc={"id": "call-1"},
            name="generate_image",
            args={"prompt": "x"},
            turn_executor=turn_executor,
            round_idx=0,
        )
