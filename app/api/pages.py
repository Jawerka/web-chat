"""HTML-страницы (Jinja2)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.api.static_assets import register_asset_rev

_ROOT = Path(__file__).resolve().parents[2]
templates = register_asset_rev(Jinja2Templates(directory=str(_ROOT / "templates")))

router = APIRouter(tags=["pages"])

_CHAT_CACHE_BUST_JS = (
    "chat.js",
    "chat-appearance.js",
    "theme-boot.js",
    "chat-lightbox.js",
    "chat-ws.js",
    "chat-composer.js",
    "chat-messages.js",
    "chat-presets.js",
    "chat-settings.js",
    "chat-preload-models.js",
    "chat/streaming-controller.js",
    "chat/send-controller.js",
    "chat/sidebar-controller.js",
)
_CHAT_CACHE_BUST_CSS = (
    "css/chat-layout.css",
    "css/chat-composer.css",
    "css/chat-sidebar.css",
    "css/chat-messages.css",
    "css/usability.css",
)


def _static_asset_cache_bust(*relative_names: str) -> str:
    """mtime-based query value so hotfixed chat JS is not served from browser cache."""
    latest = 0
    for name in relative_names:
        path = _ROOT / "static" / name
        try:
            latest = max(latest, int(path.stat().st_mtime))
        except OSError:
            continue
    return str(latest) if latest else "0"


@router.get("/login", response_class=HTMLResponse, include_in_schema=False)
async def login_page(request: Request) -> HTMLResponse:
    """Страница входа."""
    return templates.TemplateResponse(
        request,
        "login.html",
        {"title": "Вход — web-chat"},
    )


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
async def chat_page(request: Request) -> HTMLResponse:
    """Главная страница чата."""
    return templates.TemplateResponse(
        request,
        "chat.html",
        {
            "title": "web-chat",
            "static_js_v": _static_asset_cache_bust(
                *(f"js/{name}" for name in _CHAT_CACHE_BUST_JS)
            ),
            "static_css_v": _static_asset_cache_bust(*_CHAT_CACHE_BUST_CSS),
        },
    )


@router.get("/macros", response_class=HTMLResponse, include_in_schema=False)
async def macros_page(request: Request) -> HTMLResponse:
    """Страница быстрых промптов (@alias)."""
    return templates.TemplateResponse(
        request,
        "macros.html",
        {"title": "Быстрые промпты"},
    )


@router.get("/health", response_class=HTMLResponse, include_in_schema=False)
async def health_dashboard(request: Request) -> HTMLResponse:
    """Дашборд состояния сервисов."""
    return templates.TemplateResponse(
        request,
        "health.html",
        {"title": "Состояние сервисов"},
    )
