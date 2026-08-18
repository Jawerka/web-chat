"""T018: CSS contract for US4 top gap (user + waiting); no Selenium."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MESSAGES_CSS = (REPO_ROOT / "static" / "css" / "chat-messages.css").read_text(encoding="utf-8")
LAYOUT_CSS = (REPO_ROOT / "static" / "css" / "chat-layout.css").read_text(encoding="utf-8")

WAITING_NARROW = (
    ".chat-message.assistant.streaming.is-busy"
    ":not(.has-content):not(.has-images):not(.has-reasoning)"
    ":not(:has(.message-reasoning))"
)
WAITING_CLASS = ".chat-message.assistant.streaming.waiting.is-busy"
USER_BUBBLE = ".chat-message.user"
SPACE_TOKEN = re.compile(r"margin-top\s*:\s*var\(--space-[23]\)\s*;")
EXPECTED_GAP = "gap: calc(var(--space-3) + var(--space-1) / 2);"


def _rule_body(css: str, selector: str) -> str:
    """Return the first declaration block for an exact selector (no comma-lists)."""
    pattern = re.compile(
        re.escape(selector) + r"\s*\{([^{}]*)\}",
        re.DOTALL,
    )
    match = pattern.search(css)
    assert match is not None, f"selector not found: {selector}"
    return match.group(1)


def test_waiting_narrow_still_fit_content() -> None:
    body = _rule_body(MESSAGES_CSS, WAITING_NARROW)
    assert re.search(r"width\s*:\s*fit-content\s*;", body)


def test_has_live_preview_keeps_assistant_bubble_width() -> None:
    assert "--assistant-bubble-width" in MESSAGES_CSS
    # Width/padding block for live preview must remain (FR-015); do not require margin here.
    assert re.search(
        r"\.has-live-preview[^{]*\{[^}]*width\s*:\s*var\(--assistant-bubble-width",
        MESSAGES_CSS,
        re.DOTALL,
    )


def test_user_and_waiting_margin_top_use_space_tokens() -> None:
    for selector in (USER_BUBBLE, WAITING_CLASS, WAITING_NARROW):
        body = _rule_body(MESSAGES_CSS, selector)
        assert SPACE_TOKEN.search(body), f"missing space-token margin-top in {selector}"


def test_dark_theme_same_margin_top_rules() -> None:
    for selector in (USER_BUBBLE, WAITING_CLASS, WAITING_NARROW):
        dark_selector = f"body.dark-theme {selector}"
        body = _rule_body(MESSAGES_CSS, dark_selector)
        assert SPACE_TOKEN.search(body), f"missing dark-theme margin-top in {dark_selector}"


def test_chat_messages_gap_unchanged() -> None:
    body = _rule_body(LAYOUT_CSS, ".chat-messages")
    assert EXPECTED_GAP in " ".join(body.split()) or EXPECTED_GAP in body.replace("\n", " ")
    # Exact token sequence from as-is layout (ignore surrounding whitespace/comments).
    assert re.search(
        r"gap\s*:\s*calc\(\s*var\(--space-3\)\s*\+\s*var\(--space-1\)\s*/\s*2\s*\)\s*;",
        body,
    )
