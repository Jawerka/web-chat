"""Edit+Send must regenerate even while sendMessage holds _sendInFlight."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHAT_JS = (REPO_ROOT / "static" / "js" / "chat.js").read_text(encoding="utf-8")
MESSAGES_JS = (REPO_ROOT / "static" / "js" / "chat-messages.js").read_text(encoding="utf-8")
SEND_JS = (REPO_ROOT / "static" / "js" / "chat" / "send-controller.js").read_text(
    encoding="utf-8",
)


def _regen_body() -> str:
    return MESSAGES_JS.split("async function runRegenerate")[1].split("\n  function ", 1)[0]


def test_edit_send_nests_regenerate_through_inflight_lock() -> None:
    send = SEND_JS.split("if (app.editingMessageId)")[1].split("const payloadText", 1)[0]
    assert "_submitEdit(rawText)" in send
    edit = CHAT_JS.split("async _submitEdit(text)")[1].split("_cancelMessageEdit()")[0]
    assert "nestedFromSend: true" in edit
    assert "_runRegenerate(messageId" in edit

    regen = _regen_body()
    assert "nestedFromSend" in regen
    assert "_sendInFlight && !nestedFromSend" in regen
    assert "Перегенерация user" in regen


def test_nested_regenerate_does_not_own_send_lock() -> None:
    regen = _regen_body()
    assert "ownsSendLock" in regen
    assert "const ownsSendLock = !nestedFromSend" in regen
    assert "if (ownsSendLock)" in regen
    # nested path must not unconditionally clear parent lock
    assert regen.index("if (ownsSendLock)") < regen.index("_sendInFlight = false")


def test_regenerate_skip_is_logged() -> None:
    regen = _regen_body()
    assert "Перегенерация пропущена" in regen
    assert "отправка уже идёт" in regen
