"""Contracts for keeping the live SD preview visible through a streaming turn."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHAT_JS = (REPO_ROOT / "static" / "js" / "chat.js").read_text(encoding="utf-8")


def _sync_resume_progress() -> str:
    return CHAT_JS.split("  _syncResumeProgress(status = {}) {", 1)[1].split(
        "  async _resumeOngoingGeneration", 1
    )[0]


def _on_tool_done() -> str:
    return CHAT_JS.split("  onToolDone(name, summary, skipped = false) {", 1)[1].split(
        "  onProgress(msg)", 1
    )[0]


def test_resume_progress_declares_render_state_and_restores_server_progress() -> None:
    body = _sync_resume_progress()
    for name in ("hasText", "hasImages", "hasReasoning"):
        declaration = body.index(f"const {name} =")
        assert declaration < body.index(name, declaration + 1)

    assert "status.progress_label || status.progress_stage" in body
    assert "status.progress_percent" in body
    assert "status.progress_preview" in body
    assert "preview: status.progress_preview" in body
    assert "status.progress_detail" in body
    assert "this.showProgress(status.progress_label" in body
    assert "status.subagents" not in body


def test_tool_done_does_not_hide_preview_while_turn_is_live() -> None:
    body = _on_tool_done()
    live_guard = body.index(
        "const liveTurn = Boolean(this.streaming || this._generationResumeActive)"
    )
    live_branch = body.index("if (liveTurn)", live_guard)
    hide_progress = body.index("this.hideProgress()")
    assert live_branch < hide_progress

    live_body = body[live_branch:hide_progress]
    assert "if (!hasText && !hasImages)" in live_body
    assert "this.showProgress(null" in live_body
    assert "hideProgress" not in live_body
