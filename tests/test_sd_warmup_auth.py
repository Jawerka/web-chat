"""Auth для прогрева SD: loopback без cookie, LAN — 401."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import settings
from app.db.session import dispose_database, init_db
from app.main import create_app
from app.security.access import is_loopback_ip
from tests.safety import assert_not_using_production_database, safe_configure_database


def test_is_loopback_ip() -> None:
    assert is_loopback_ip("127.0.0.1") is True
    assert is_loopback_ip("::1") is True
    assert is_loopback_ip("::ffff:127.0.0.1") is True
    assert is_loopback_ip("192.168.88.10") is False
    assert is_loopback_ip("unknown") is False
    assert is_loopback_ip(None) is False


@pytest.fixture
async def auth_client(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """ASGI-клиент с AUTH_ENABLED и заглушкой SD (без :7860)."""
    await dispose_database()
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(
        settings,
        "auth_secret",
        "test-auth-secret-key-32chars-minimum!!",
    )
    monkeypatch.setattr(settings, "trusted_internal_allow_loopback", False)

    async def _fake_warmup(*_args, **_kwargs):
        return None

    monkeypatch.setattr(
        "app.api.config_api.fetch_sd_selected_checkpoint",
        AsyncMock(return_value="mock.safetensors"),
    )
    monkeypatch.setattr(
        "app.api.config_api._apply_sd_checkpoint",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.api.config_api.run_sd_warmup_load",
        AsyncMock(side_effect=_fake_warmup),
    )

    db_file = tmp_path / "sd_warmup_auth.sqlite"
    safe_configure_database(f"sqlite+aiosqlite:///{db_file}")
    await init_db()
    assert_not_using_production_database()
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await dispose_database()


@pytest.mark.asyncio
async def test_loopback_sd_warmup_paths_not_401(auth_client: AsyncClient) -> None:
    """POST обоих путей прогрева с loopback без cookie — не 401."""
    for path in ("/api/sd-warmup", "/api/config/sd-warmup"):
        resp = await auth_client.post(path, json={})
        assert resp.status_code != 401, f"{path} → {resp.status_code} {resp.text}"
        assert resp.status_code == 200
        assert resp.json().get("ok") is True


@pytest.mark.asyncio
async def test_non_loopback_sd_warmup_requires_auth(
    auth_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Не-loopback без cookie на прогрев — 401."""
    monkeypatch.setattr(
        "app.middleware.session_auth.client_ip_from_request",
        lambda _req: "192.168.88.10",
    )
    for path in ("/api/sd-warmup", "/api/config/sd-warmup"):
        resp = await auth_client.post(path, json={})
        assert resp.status_code == 401, f"{path} → {resp.status_code}"
        assert resp.json().get("code") == "auth_required"


@pytest.mark.asyncio
async def test_conversations_loopback_still_requires_auth(
    auth_client: AsyncClient,
) -> None:
    """GET /api/conversations с loopback без cookie — по-прежнему 401."""
    resp = await auth_client.get("/api/conversations")
    assert resp.status_code == 401
    assert resp.json().get("code") == "auth_required"
