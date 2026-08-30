"""T026: клиент сохраняет метку субагента после done (FR-012); summary без trace_json."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHAT_JS = (REPO_ROOT / "static" / "js" / "chat.js").read_text(encoding="utf-8")
MESSAGES_JS = (REPO_ROOT / "static" / "js" / "chat-messages.js").read_text(encoding="utf-8")
MESSAGES_CSS = (REPO_ROOT / "static" / "css" / "chat-messages.css").read_text(encoding="utf-8")


def test_settle_keeps_status_when_subagents_present() -> None:
    assert "_settleStreamElement" in CHAT_JS
    assert "hasSubagents" in CHAT_JS
    assert 'status.classList.toggle("hidden", !hasSubagents)' in CHAT_JS or (
        "status.classList.toggle('hidden', !hasSubagents)" in CHAT_JS
    )
    assert "status?.classList.add('hidden')" not in CHAT_JS.split("_settleStreamElement")[1].split(
        "_settleAllStreamRows"
    )[0]


def test_sync_final_attaches_history_badge() -> None:
    after = CHAT_JS.split("async _syncFinalAssistantText")[1]
    chunk = after.split("async _completeGenerationUi")[0]
    assert "attachHistorySubagentBadge" in chunk
    assert "content_json" in chunk


def test_terminal_summary_uses_details_without_trace() -> None:
    assert "message-reasoning" in MESSAGES_JS
    assert "message-reasoning-body" in MESSAGES_JS
    assert "message-subagent-details" not in MESSAGES_JS
    assert "message-subagent-details" not in MESSAGES_CSS
    assert "includeSummary: false" in MESSAGES_JS or "includeSummary:false" in MESSAGES_JS.replace(
        " ", ""
    )
    assert "trace_json" not in MESSAGES_JS
    assert ".message-subagent:has(.message-reasoning)" in MESSAGES_CSS
    assert ".message-status-pill.hidden" in MESSAGES_CSS
