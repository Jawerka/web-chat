"""
Middleware: редирект на /login и 401 для API без сессии.
"""

from __future__ import annotations

from urllib.parse import quote

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response

from app.config import settings
from app.security.access import client_ip_from_request, is_loopback_ip
from app.security.trusted_internal import is_trusted_internal_request
from app.services.auth_service import session_user_id_from_request

_PUBLIC_PREFIXES = (
    "/static/",
)

_PUBLIC_EXACT = (
    "/favicon.ico",
    "/login",
    "/api/auth/login",
    "/api/auth/logout",
    "/api/health",
    "/api/config",
)

_SD_WARMUP_LOOPBACK_PATHS = frozenset({
    "/api/sd-warmup",
    "/api/config/sd-warmup",
})


def _is_public_path(path: str) -> bool:
    if path in _PUBLIC_EXACT:
        return True
    return any(path.startswith(prefix) for prefix in _PUBLIC_PREFIXES)


def _is_sd_bridge_token_fetch(request: Request) -> bool:
    """SD extension on .52: одноразовый token вместо cookie."""
    return request.method == "GET" and request.url.path.startswith("/api/sd-bridge/import/")


def _is_loopback_sd_warmup(request: Request) -> bool:
    """Прогрев SD с loopback без cookie (скрипты на этом хосте)."""
    if request.method != "POST":
        return False
    if request.url.path not in _SD_WARMUP_LOOPBACK_PATHS:
        return False
    return is_loopback_ip(client_ip_from_request(request))


class SessionAuthMiddleware(BaseHTTPMiddleware):
    """Требовать сессию для HTML и REST (кроме публичных путей)."""

    async def dispatch(self, request: Request, call_next) -> Response:
        if not settings.auth_enabled:
            return await call_next(request)

        path = request.url.path
        if _is_public_path(path):
            return await call_next(request)

        if _is_sd_bridge_token_fetch(request):
            return await call_next(request)

        if is_trusted_internal_request(request):
            return await call_next(request)

        user_id = session_user_id_from_request(request)
        if user_id is not None:
            # Middleware also protects page routes that do not resolve a
            # RequestUser dependency. A disabled account must not keep access
            # merely because its signed cookie has not expired yet.
            from app.db.repositories import UserRepository
            from app.db.session import async_session_factory

            async with async_session_factory() as session:
                user = await UserRepository(session).get_by_id(user_id)
            if user is not None and user.is_active:
                return await call_next(request)

        if _is_loopback_sd_warmup(request):
            return await call_next(request)

        if path.startswith("/api/") or path.startswith("/media/"):
            return JSONResponse(
                status_code=401,
                content={"detail": "Требуется вход", "code": "auth_required"},
            )

        if path.startswith("/ws/"):
            return await call_next(request)

        next_url = quote(path)
        return RedirectResponse(url=f"/login?next={next_url}", status_code=302)
