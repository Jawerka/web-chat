"""Доверенные IP внутренних сервисов."""

from __future__ import annotations

import base64
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import settings
from app.security.trusted_internal import (
    get_trusted_internal_ips,
    host_from_url,
    invalidate_trusted_internal_cache,
    is_trusted_internal_path,
    refresh_trusted_internal_from_settings,
    register_integration_urls,
    replace_integration_urls,
    resolve_host_to_ips,
)

MINIMAL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def test_host_from_url() -> None:
    assert host_from_url("http://192.168.88.41:8989/v1") == "192.168.88.41"


def test_resolve_literal_ip() -> None:
    assert "192.168.88.41" in resolve_host_to_ips("192.168.88.41")


def test_is_trusted_internal_path() -> None:
    assert is_trusted_internal_path("/media/asset/x/llm")
    assert is_trusted_internal_path("/api/health/logs")
    assert is_trusted_internal_path("/api/prompt-macros")
    assert not is_trusted_internal_path("/api/conversations")
    assert not is_trusted_internal_path("/api/prompt-macros/abc")


def test_register_integration_urls_adds_host(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.security import trusted_internal as ti

    monkeypatch.setattr(ti, "_dynamic_hosts", set())
    invalidate_trusted_internal_cache()
    register_integration_urls("http://10.20.30.40:8989/v1", None)
    assert "10.20.30.40" in ti._dynamic_hosts
    ips = get_trusted_internal_ips()
    assert "10.20.30.40" in ips


def test_dns_resolution_uses_ttl_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.security import trusted_internal as ti

    calls = 0

    def fake_getaddrinfo(*_args: object, **_kwargs: object) -> list[tuple]:
        nonlocal calls
        calls += 1
        return [(None, None, None, None, ("10.0.0.25", 8989))]

    monkeypatch.setattr(ti.socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(settings, "trusted_internal_dns_ttl_sec", 60)
    ti.invalidate_dns_cache()

    assert resolve_host_to_ips("llm.internal.test") == frozenset({"10.0.0.25"})
    assert resolve_host_to_ips("llm.internal.test") == frozenset({"10.0.0.25"})
    assert calls == 1

    ti.invalidate_dns_cache()
    resolve_host_to_ips("llm.internal.test")
    assert calls == 2


def test_replace_integration_urls_removes_stale_hosts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.security import trusted_internal as ti

    monkeypatch.setattr(settings, "auth_enabled", False)
    monkeypatch.setattr(ti, "_dynamic_hosts", {"old.internal.test", "keep.internal.test"})
    invalidate_trusted_internal_cache()

    replace_integration_urls("http://new.internal.test:8989/v1", None)

    assert ti._dynamic_hosts == {"new.internal.test"}


@pytest.mark.asyncio
async def test_media_llm_allowed_for_trusted_loopback(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.db import session as db_session
    from app.services.media_service import MediaService

    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "trusted_internal_allow_loopback", True)
    refresh_trusted_internal_from_settings()

    async with db_session.async_session_factory() as session:
        service = MediaService(session)
        asset = await service.create_from_bytes(MINIMAL_PNG, "image/png")
        await session.commit()
        asset_id = asset.id

    resp = await client.get(f"/media/asset/{asset_id}/llm")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_media_llm_upload_allowed_when_referenced_by_attachment(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.db import session as db_session
    from app.db.repositories import AttachmentRepository
    from app.services.auth_service import ensure_bootstrap_admin
    from app.services.gallery_owner import ensure_user_media_token
    from app.services.media_asset_crypto import encrypt_upload_payload

    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "auth_secret", "test-auth-secret-key-32chars-minimum!!")
    monkeypatch.setattr(settings, "trusted_internal_allow_loopback", True)
    refresh_trusted_internal_from_settings()

    async with db_session.async_session_factory() as session:
        user = await ensure_bootstrap_admin(session)
        await ensure_user_media_token(user)
        asset = await encrypt_upload_payload(
            session,
            user,
            data=MINIMAL_PNG,
            thumb_data=None,
            mime_type="image/png",
            original_name="upload.png",
            sd=None,
        )
        await AttachmentRepository(session).create(
            attachment_id=uuid.uuid4(),
            original_name="upload.png",
            mime_type="image/png",
            size_bytes=len(MINIMAL_PNG),
            storage_path="",
            media_asset_id=asset.id,
        )
        await session.commit()
        asset_id = asset.id

    resp = await client.get(f"/media/asset/{asset_id}/llm")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_media_llm_upload_denied_for_trusted_without_attachment(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.db import session as db_session
    from app.services.auth_service import ensure_bootstrap_admin
    from app.services.gallery_owner import ensure_user_media_token
    from app.services.media_asset_crypto import encrypt_upload_payload

    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "auth_secret", "test-auth-secret-key-32chars-minimum!!")
    monkeypatch.setattr(settings, "trusted_internal_allow_loopback", True)
    refresh_trusted_internal_from_settings()

    async with db_session.async_session_factory() as session:
        user = await ensure_bootstrap_admin(session)
        await ensure_user_media_token(user)
        asset = await encrypt_upload_payload(
            session,
            user,
            data=MINIMAL_PNG,
            thumb_data=None,
            mime_type="image/png",
            original_name="orphan.png",
            sd=None,
        )
        await session.commit()
        asset_id = asset.id

    resp = await client.get(f"/media/asset/{asset_id}/llm")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_media_llm_denied_without_trust(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.db.session import dispose_database, init_db
    from app.main import create_app
    from tests.safety import safe_configure_database

    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "trusted_internal_allow_loopback", False)
    monkeypatch.setattr(settings, "llm_base_url", "http://192.168.99.99:8989/v1")
    monkeypatch.setattr(settings, "trusted_internal_ips", "")
    from app.security import trusted_internal as ti

    monkeypatch.setattr(ti, "_dynamic_hosts", set())
    invalidate_trusted_internal_cache()
    refresh_trusted_internal_from_settings()

    await dispose_database()
    db_url = f"sqlite+aiosqlite:///{tmp_path / 't.sqlite'}"
    safe_configure_database(db_url)
    await init_db()
    app = create_app()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get(f"/media/asset/{uuid.uuid4()}/llm")
        # Asset existence is intentionally hidden from untrusted callers.
        assert resp.status_code == 404

    await dispose_database()


@pytest.mark.asyncio
async def test_health_logs_via_trusted_loopback_requires_session(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "trusted_internal_allow_loopback", True)
    refresh_trusted_internal_from_settings()
    response = await client.get("/api/health/logs?limit=50")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_prompt_macros_list_via_trusted_loopback(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "trusted_internal_allow_loopback", True)
    refresh_trusted_internal_from_settings()
    response = await client.get("/api/prompt-macros")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_sync_trusted_internal_endpoint(
    admin_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "auth_enabled", False)
    resp = await admin_client.post(
        "/api/config/trusted-internal/sync",
        json={"llm_base_url": "http://192.168.70.70:8989/v1", "sd_webui_url": None},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "192.168.70.70" in data.get("ui_hosts", [])
    assert data.get("ip_count", 0) >= 1


@pytest.mark.asyncio
async def test_sync_trusted_internal_requires_admin_without_auth(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "auth_enabled", False)
    response = await client.post(
        "/api/config/trusted-internal/sync",
        json={"llm_base_url": "http://192.168.70.70:8989/v1", "sd_webui_url": None},
    )
    assert response.status_code == 503
