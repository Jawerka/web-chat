"""Bearer-проверка и scope MCP на активную сессию и владельца беседы."""

from __future__ import annotations

import uuid
from typing import Any

from fastmcp.server.auth import TokenVerifier
from fastmcp.server.auth.auth import AccessToken

from app.config import settings
from app.integrations.mcp_loop import run_on_main_loop
from app.security.session_tokens import load_session_token

MCP_SCOPES = ("conversation:read", "conversation:write", "sd:run", "web:search")


async def _active_user_claims(user_id: uuid.UUID) -> dict[str, str] | None:
    from app.db.repositories import UserRepository
    from app.db.session import async_session_factory

    async with async_session_factory() as session:
        user = await UserRepository(session).get_by_id(user_id)
        if user is None or not user.is_active:
            return None
        return {"sub": str(user.id), "role": str(user.role)}


class WebChatSessionTokenVerifier(TokenVerifier):
    """Проверяет MCP Bearer как действующую web-chat session token."""

    async def verify_token(self, token: str) -> AccessToken | None:
        if not settings.auth_enabled:
            return None
        user_id = load_session_token(
            token,
            secret=settings.auth_secret,
            max_age_sec=settings.auth_session_max_age_sec,
        )
        if user_id is None:
            return None
        try:
            claims = await run_on_main_loop(_active_user_claims(user_id))
        except RuntimeError:
            return None
        if claims is None:
            return None
        return AccessToken(
            token=token,
            client_id=claims["sub"],
            scopes=list(MCP_SCOPES),
            expires_at=None,
            claims=claims,
        )


def current_mcp_user_id() -> uuid.UUID:
    """Пользователь из уже проверенного access token FastMCP."""
    from fastmcp.server.dependencies import get_access_token

    access = get_access_token()
    claims: dict[str, Any] = getattr(access, "claims", {}) or {}
    try:
        return uuid.UUID(str(claims["sub"]))
    except (KeyError, ValueError) as exc:
        raise PermissionError("MCP token has no user scope") from exc


async def _assert_conversation_owner(
    conversation_id: uuid.UUID,
    owner_user_id: uuid.UUID,
) -> None:
    from app.db.repositories import ConversationRepository
    from app.db.session import async_session_factory

    async with async_session_factory() as session:
        conversation = await ConversationRepository(session).get_by_id_for_owner(
            conversation_id,
            owner_user_id=owner_user_id,
        )
        if conversation is None:
            raise PermissionError("Беседа не найдена")


async def authorize_mcp_conversation(
    raw_conversation_id: str,
    owner_user_id: uuid.UUID,
) -> uuid.UUID:
    """Проверить UUID и доступ активного пользователя к беседе."""
    try:
        conversation_id = uuid.UUID(str(raw_conversation_id))
    except ValueError as exc:
        raise ValueError("Укажите корректный conversation_id") from exc
    try:
        await run_on_main_loop(_assert_conversation_owner(conversation_id, owner_user_id))
    except RuntimeError as exc:
        raise PermissionError("Сервис приложения недоступен") from exc
    return conversation_id


def build_mcp_auth():
    """Создать FastMCP verifier; MCP закрыт даже при auth app off."""
    return WebChatSessionTokenVerifier()
