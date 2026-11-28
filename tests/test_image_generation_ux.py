"""Контракты интерфейса генерации: порядок блоков и восстановление сетки."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_stream_and_resume_put_status_before_body():
    stream = (ROOT / "static/js/chat/streaming-controller.js").read_text(encoding="utf-8")
    template = stream.split("el.innerHTML = `", 1)[1].split("`;", 1)[0]
    assert template.index("MESSAGE_STATUS_HTML") < template.index("message-bubble")
    messages = (ROOT / "static/js/chat-messages.js").read_text(encoding="utf-8")
    resume = messages.split("function ensureAssistantStreamShell", 1)[1].split("return el;", 1)[0]
    assert "el.prepend(status)" in resume
    assert "el.append(bubble, images)" in resume


def test_numbering_applies_to_loaded_and_appended_images():
    messages = (ROOT / "static/js/chat-messages.js").read_text(encoding="utf-8")
    for name, end in [
        ("syncAssistantLayoutClasses", "function ensureAssistantStreamShell"),
        ("setGridImages", "function numberImageFrames"),
        ("appendImagesToGrid", "function syncStreamImagesFromServer"),
    ]:
        body = messages.split(f"function {name}", 1)[1].split(end, 1)[0]
        assert "numberImageFrames(grid)" in body
