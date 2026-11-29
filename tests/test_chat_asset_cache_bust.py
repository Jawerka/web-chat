"""Версионирование интерактивных ресурсов страницы чата."""

from __future__ import annotations

from app.api.pages import _CHAT_CACHE_BUST_CSS, _CHAT_CACHE_BUST_JS


def test_chat_page_cache_bust_covers_live_sidebar_and_lightbox_assets() -> None:
    assert "css/chat-layout.css" in _CHAT_CACHE_BUST_CSS
    assert "css/chat-composer.css" in _CHAT_CACHE_BUST_CSS
    assert "css/chat-sidebar.css" in _CHAT_CACHE_BUST_CSS
    assert "chat-appearance.js" in _CHAT_CACHE_BUST_JS
    assert "theme-boot.js" in _CHAT_CACHE_BUST_JS
    assert "chat-lightbox.js" in _CHAT_CACHE_BUST_JS


def test_chat_template_versions_the_stylesheets_used_by_mode_toolbar() -> None:
    from pathlib import Path

    template = Path(__file__).parents[1] / "templates" / "chat.html"
    content = template.read_text(encoding="utf-8")
    assert '/static/css/chat-layout.css?v={{ static_css_v }}' in content
    assert '/static/css/chat-composer.css?v={{ static_css_v }}' in content
    assert '/static/js/chat-appearance.js?v={{ static_js_v }}' in content
    assert '/static/js/theme-boot.js?v={{ static_js_v }}' in content
