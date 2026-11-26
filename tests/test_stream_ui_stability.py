"""011-stream-ui-stability: CSS/JS file contracts (no Selenium, no live LLM/SD)."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MESSAGES_CSS = (REPO_ROOT / "static" / "css" / "chat-messages.css").read_text(encoding="utf-8")
CHAT_JS = (REPO_ROOT / "static" / "js" / "chat.js").read_text(encoding="utf-8")
PRELOAD_JS = (REPO_ROOT / "static" / "js" / "chat-preload-models.js").read_text(encoding="utf-8")
STREAM_JS = (REPO_ROOT / "static" / "js" / "chat" / "streaming-controller.js").read_text(
    encoding="utf-8",
)

WAITING_NARROW = (
    ".chat-message.assistant.streaming.is-busy"
    ":not(.has-content):not(.has-images):not(.has-reasoning)"
    ":not(:has(.message-reasoning))"
)
WIDE_BUSY_BLOCK = re.compile(
    r"\.chat-message\.assistant\.streaming\.is-busy\.has-content\s*,\s*"
    r"\.chat-message\.assistant\.streaming\.is-busy\.has-images\s*,\s*"
    r"\.chat-message\.assistant\.streaming\.is-busy\.has-reasoning\s*,\s*"
    r"\.chat-message\.assistant\.streaming\.is-busy:has\(\.message-reasoning\)\s*"
    r"\{([^{}]+)\}",
    re.DOTALL,
)
DARK_WIDE_BUSY_BLOCK = re.compile(
    r"body\.dark-theme\s+\.chat-message\.assistant\.streaming\.is-busy\.has-content\s*,\s*"
    r"body\.dark-theme\s+\.chat-message\.assistant\.streaming\.is-busy\.has-images\s*,\s*"
    r"body\.dark-theme\s+\.chat-message\.assistant\.streaming\.is-busy\.has-reasoning\s*,\s*"
    r"body\.dark-theme\s+\.chat-message\.assistant\.streaming\.is-busy:has\(\.message-reasoning\)\s*"
    r"\{([^{}]+)\}",
    re.DOTALL,
)


def _rule_body(css: str, selector: str) -> str:
    pattern = re.compile(re.escape(selector) + r"\s*\{([^{}]*)\}", re.DOTALL)
    match = pattern.search(css)
    assert match is not None, f"selector not found: {selector}"
    return match.group(1)


def test_narrow_waiting_still_fit_content() -> None:
    body = _rule_body(MESSAGES_CSS, WAITING_NARROW)
    assert re.search(r"width\s*:\s*fit-content\s*;", body)


def test_wide_busy_has_stable_margin_top() -> None:
    match = WIDE_BUSY_BLOCK.search(MESSAGES_CSS)
    assert match is not None, "wide busy selector block not found"
    body = match.group(1)
    assert re.search(r"margin-top\s*:\s*var\(--space-2\)\s*;", body)
    dark = DARK_WIDE_BUSY_BLOCK.search(MESSAGES_CSS)
    assert dark is not None, "dark-theme wide busy block not found"
    assert re.search(r"margin-top\s*:\s*var\(--space-2\)\s*;", dark.group(1))


def test_wide_busy_does_not_transition_width_or_padding() -> None:
    match = WIDE_BUSY_BLOCK.search(MESSAGES_CSS)
    assert match is not None
    body = match.group(1)
    assert "transition" in body
    trans = body.split("transition", 1)[1]
    assert not re.search(r"\bwidth\b", trans)
    assert not re.search(r"\bpadding\b", trans)
    assert "max-width" not in trans


def test_show_progress_does_not_force_waiting_on_body_bubble() -> None:
    assert "_syncBusyWaitingClasses" in CHAT_JS
    assert "_streamBubbleHasBody" in CHAT_JS
    helper = CHAT_JS.split(" _syncBusyWaitingClasses()")[1].split("hideProgress(")[0]
    assert "classList.remove('waiting')" in helper
    assert "classList.add('waiting')" in helper
    remove_idx = helper.index("classList.remove('waiting')")
    add_idx = helper.index("classList.add('waiting')")
    assert remove_idx < add_idx
    assert "else" in helper[remove_idx:add_idx]
    has_body = CHAT_JS.split(" _streamBubbleHasBody()")[1].split("_syncBusyWaitingClasses()")[0]
    assert "message-reasoning" in has_body
    assert "message-bubble" in has_body
    assert "message-images" in has_body
    assert "has-reasoning" in has_body
    show = CHAT_JS.split("showProgress(text,")[1].split("  _streamBubbleHasBody()")[0]
    assert "sameProgressSnapshot" in show
    assert "classList.add('waiting')" not in show
    assert "has-reasoning-wait" not in CHAT_JS
    assert "has-reasoning-wait" not in MESSAGES_CSS


def test_narrow_pill_excludes_reasoning_in_dom() -> None:
    assert ":not(:has(.message-reasoning))" in WAITING_NARROW
    body = _rule_body(MESSAGES_CSS, WAITING_NARROW)
    assert re.search(r"width\s*:\s*fit-content\s*;", body)
    assert ":not(:has(.message-reasoning))" in MESSAGES_CSS


def test_show_info_default_autohide_positive() -> None:
    assert re.search(r"showInfo\(msg,\s*autoHideMs\s*=\s*4000\)", CHAT_JS)
    assert "alreadyVisibleInfo" in CHAT_JS
    show_info = CHAT_JS.split("showInfo(msg,")[1].split("hideError()")[0]
    assert "classList.contains('hidden')" in show_info
    assert "textContent === msg" in show_info


def test_ensure_before_send_hides_leftover_info() -> None:
    fn = PRELOAD_JS.split("async function ensureBeforeSend")[1].split("async function run")[0]
    assert "classList.contains('is-info')" in fn
    assert "hideError" in fn
    assert "finally" in fn


def test_reasoning_scroll_only_when_height_changes() -> None:
    fn = STREAM_JS.split("function onReasoningDelta")[1].split("window.WebChatStreaming")[0]
    assert "offsetHeight" in fn
    assert "prevHeight" in fn
    assert "nextHeight !== prevHeight" in fn
    assert fn.index("_scheduleScrollToBottom") > fn.index("nextHeight !== prevHeight")


def test_assistant_margin_top_stable_without_busy() -> None:
    body = _rule_body(MESSAGES_CSS, ".chat-message.assistant")
    assert re.search(r"margin-top\s*:\s*var\(--space-2\)\s*;", body)
    dark = _rule_body(MESSAGES_CSS, "body.dark-theme .chat-message.assistant")
    assert re.search(r"margin-top\s*:\s*var\(--space-2\)\s*;", dark)
    user = _rule_body(MESSAGES_CSS, ".chat-message.user")
    assert re.search(r"margin-top\s*:\s*var\(--space-2\)\s*;", user)


def test_progress_scroll_only_when_height_changes() -> None:
    helper = CHAT_JS.split("  _scheduleScrollToBottomIfStreamGrew(prevHeight) {")[1].split(
        "  _scheduleScrollToBottom(force",
    )[0]
    assert "offsetHeight" in helper
    assert "nextHeight !== prevHeight" in helper
    show = CHAT_JS.split("showProgress(text,")[1].split("_streamBubbleHasBody()")[0]
    assert "offsetHeight" in show
    assert "_scheduleScrollToBottomIfStreamGrew" in show
    on_prog = CHAT_JS.split("  onProgress(msg) {")[1].split("  _setConvInProgress(")[0]
    assert "prevHeight" in on_prog
    assert "_scheduleScrollToBottomIfStreamGrew" in on_prog
    assert "_scheduleScrollToBottom();" not in on_prog


def test_visible_status_detail_does_not_hide_parent_status() -> None:
    hidden_rule = re.search(
        r"\.chat-message\.assistant \.message-status\.hidden\s*\{([^{}]+)\}",
        MESSAGES_CSS,
        re.DOTALL,
    )
    assert hidden_rule is not None
    assert ":has(.message-status-detail:not(.hidden))" not in hidden_rule.group(0)
    visible_detail_rule = re.search(
        r"\.chat-message\.assistant \.message-status:not\(\.hidden\):has\("
        r"\.message-status-detail:not\(\.hidden\)\)\s*\{([^{}]+)\}",
        MESSAGES_CSS,
        re.DOTALL,
    )
    assert visible_detail_rule is not None
    assert re.search(r"max-height\s*:\s*none\s*;", visible_detail_rule.group(1))
    assert re.search(r"overflow\s*:\s*visible\s*;", visible_detail_rule.group(1))
