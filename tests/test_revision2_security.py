"""Локальные регрессии повторной ревизии безопасности."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

from app.config import settings
from app.integrations.runtime_config import parse_integration_overrides, parse_optional_url
from app.services.media_service import MediaService, _assert_public_fetch_target


def test_mcp_tool_executor_requires_exact_owner_conversation_for_media() -> None:
    from types import SimpleNamespace

    from app.integrations.tool_executor import ToolExecutor

    owner_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    other_conversation_id = uuid.uuid4()
    executor = ToolExecutor(
        conversation_id=conversation_id,
        owner_user_id=owner_id,
    )
    executor._assert_attachment_scope(SimpleNamespace(
        id=uuid.uuid4(), conversation_id=conversation_id,
    ))
    for attachment_conversation_id in (None, other_conversation_id):
        with pytest.raises(ValueError, match="текущей беседе"):
            executor._assert_attachment_scope(SimpleNamespace(
                id=uuid.uuid4(), conversation_id=attachment_conversation_id,
            ))

    executor._assert_media_asset_scope(SimpleNamespace(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        owner_user_id=owner_id,
    ))
    for asset_conversation_id, asset_owner_id in (
        (None, owner_id),
        (other_conversation_id, owner_id),
        (conversation_id, uuid.uuid4()),
    ):
        with pytest.raises(ValueError):
            executor._assert_media_asset_scope(SimpleNamespace(
                id=uuid.uuid4(),
                conversation_id=asset_conversation_id,
                owner_user_id=asset_owner_id,
            ))


def test_http_route_auth_matrix_has_only_explicit_public_exceptions() -> None:
    from fastapi.routing import APIRoute

    from app.main import create_app
    from app.middleware.session_auth import SessionAuthMiddleware, _is_public_path
    from app.services.request_user import require_admin

    app = create_app()
    assert any(item.cls is SessionAuthMiddleware for item in app.user_middleware)
    token_routes = {("GET", "/api/sd-bridge/import/{token}")}
    loopback_routes = {
        ("POST", "/api/sd-warmup"),
        ("POST", "/api/config/sd-warmup"),
    }
    public_routes: set[tuple[str, str]] = set()
    special_routes: set[tuple[str, str]] = set()
    middleware_protected_routes: set[tuple[str, str]] = set()
    all_routes: set[tuple[str, str]] = set()
    route_map: dict[tuple[str, str], APIRoute] = {}

    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        for method in route.methods or ():
            key = (method, route.path)
            all_routes.add(key)
            route_map[key] = route
            if _is_public_path(route.path):
                public_routes.add(key)
            elif key in token_routes | loopback_routes:
                special_routes.add(key)
            else:
                # SessionAuthMiddleware gates every route outside the deliberately
                # narrow public, one-time-token, and loopback-only exceptions.
                middleware_protected_routes.add(key)

    assert ("GET", "/api/health") in public_routes
    assert ("GET", "/api/config") in public_routes
    assert token_routes <= special_routes
    assert loopback_routes <= special_routes
    assert middleware_protected_routes
    assert all_routes == public_routes | special_routes | middleware_protected_routes

    admin_routes = {
        ("GET", "/api/logs"),
        ("POST", "/api/logs/client"),
        ("DELETE", "/api/logs"),
        ("POST", "/api/gallery/cleanup-orphans"),
        ("DELETE", "/api/gallery/all"),
        ("DELETE", "/api/gallery/disk/{filename}"),
        ("PATCH", "/api/presets/{preset_id}"),
        ("POST", "/api/presets/{preset_id}/set-default"),
        ("POST", "/api/prompt-macros/reindex-embeddings"),
        ("POST", "/api/prompt-macros"),
        ("PATCH", "/api/prompt-macros/{macro_id}"),
        ("DELETE", "/api/prompt-macros/{macro_id}"),
        ("POST", "/api/config/trusted-internal/sync"),
        ("POST", "/api/config/sd-models/select"),
    }

    def dependency_calls(dependant) -> set[object]:
        calls = {dependant.call}
        for child in dependant.dependencies:
            calls.update(dependency_calls(child))
        return calls

    assert admin_routes <= middleware_protected_routes
    for key in admin_routes:
        assert require_admin in dependency_calls(route_map[key].dependant), key
    assert not _is_public_path("/login/forward")
    assert not _is_public_path("/api/auth/logout-admin")


@pytest.mark.asyncio
async def test_admin_mutations_fail_closed_without_auth(client: AsyncClient) -> None:
    cases = [
        ("get", "/api/logs", None),
        ("post", "/api/logs/client", {"lines": ["test"]}),
        ("delete", "/api/gallery/all", None),
        ("post", "/api/gallery/cleanup-orphans", None),
        ("patch", "/api/presets/00000000-0000-0000-0000-000000000099", {
            "system_prompt": "test",
        }),
        ("post", "/api/prompt-macros", {
            "category": "other", "alias": "security_test", "body": "test",
        }),
        ("post", "/api/config/trusted-internal/sync", {
            "llm_base_url": "http://127.0.0.1:9/v1",
        }),
        ("post", "/api/config/sd-models/select", {"title": "unchanged"}),
    ]
    for method, path, body in cases:
        response = await client.request(method, path, json=body)
        assert response.status_code == 503, (method, path, response.text)


@pytest.mark.asyncio
async def test_non_admin_cannot_write_server_configuration(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.db import session as db_session
    from app.db.models import UserRole
    from app.db.repositories import UserRepository
    from app.security.passwords import LEGACY_HEADER_PASSWORD_HASH
    from app.security.session_tokens import create_session_token

    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "auth_secret", "revision2-test-secret-value-32chars")
    async with db_session.async_session_factory() as session:
        user = await UserRepository(session).create_user(
            login="revision2-user",
            display_name="Revision 2 User",
            password_hash=LEGACY_HEADER_PASSWORD_HASH,
            role=UserRole.USER,
        )
        await session.commit()
        token = create_session_token(user_id=user.id, secret=settings.auth_secret)

    response = await client.post(
        "/api/config/trusted-internal/sync",
        json={"llm_base_url": "http://127.0.0.1:9000/v1"},
        cookies={"webchat_session": token},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_inactive_user_cannot_open_page_with_valid_cookie(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.db import session as db_session
    from app.db.models import UserRole
    from app.db.repositories import UserRepository
    from app.security.passwords import LEGACY_HEADER_PASSWORD_HASH
    from app.security.session_tokens import create_session_token

    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "auth_secret", "revision2-test-secret-value-32chars")
    async with db_session.async_session_factory() as session:
        user = await UserRepository(session).create_user(
            login="revision2-inactive",
            display_name="Inactive User",
            password_hash=LEGACY_HEADER_PASSWORD_HASH,
            role=UserRole.USER,
        )
        user.is_active = False
        await session.commit()
        token = create_session_token(user_id=user.id, secret=settings.auth_secret)

    response = await client.get("/", cookies={"webchat_session": token})
    assert response.status_code == 302
    assert response.headers["location"].startswith("/login?next=")


def test_integration_url_parser_rejects_credentials_and_bad_ports() -> None:
    assert parse_optional_url("http://user:pass@example.test/v1") is None
    assert parse_optional_url("http://example.test:bad/v1") is None
    assert parse_optional_url("file:///etc/passwd") is None


def test_non_admin_ws_url_overrides_are_restricted(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "llm_base_url", "http://192.168.88.37:8989/v1")
    monkeypatch.setattr(settings, "sd_webui_url", "http://192.168.88.52:7860")
    overrides = parse_integration_overrides({
        "llm_base_url": "http://attacker.example/v1",
        "sd_webui_url": "http://attacker.example/sd",
    })
    assert overrides.llm_base_url is None
    assert overrides.sd_webui_url is None


@pytest.mark.asyncio
async def test_private_and_loopback_media_targets_are_rejected() -> None:
    for url in (
        "http://127.0.0.1:8090/secret",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/image.png",
    ):
        with pytest.raises(ValueError, match="локальному или служебному"):
            await _assert_public_fetch_target(url)


@pytest.mark.asyncio
async def test_history_enrichment_does_not_fetch_external_images(
    isolated_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock

    from app.services import media_service

    fetch = AsyncMock(side_effect=AssertionError("external fetch must not run"))
    monkeypatch.setattr(media_service, "_fetch_url_bytes", fetch)
    async with isolated_session_factory() as session:
        enriched, _ = await MediaService(session).enrich_message_content_json(
            {"images": ["https://images.example.test/photo.png"]},
            conversation_id=None,
        )
    assert enriched["images"] == ["https://images.example.test/photo.png"]
    fetch.assert_not_awaited()
