"""Сессия и владелец проверяются до WebSocket accept (015/US1)."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.config import settings
from app.db import session as db_session
from app.db.repositories import ConversationRepository, PresetRepository, UserRepository
from app.main import create_app
from app.security.passwords import LEGACY_HEADER_PASSWORD_HASH
from app.security.session_tokens import create_session_token
from tests.safety import safe_configure_database


@pytest.fixture
def ws_auth_client(tmp_path, monkeypatch):
    async def seed():
        await db_session.dispose_database()
        safe_configure_database(f"sqlite+aiosqlite:///{tmp_path / 'ws-auth.sqlite'}")
        await db_session.init_db()
        async with db_session.async_session_factory() as session:
            repo = UserRepository(session)
            ids = {}
            for name in ["owner", "other", "inactive"]:
                user = await repo.create_user(
                    login=name, display_name=name, password_hash=LEGACY_HEADER_PASSWORD_HASH
                )
                user.is_active = name != "inactive"
                ids[name] = user.id
            preset = await PresetRepository(session).get_default()
            conv = await ConversationRepository(session).create(
                title="[pytest] ws-auth", preset_id=preset.id, owner_user_id=ids["owner"]
            )
            ids["conversation"] = conv.id
            await session.commit()
            return ids

    ids = asyncio.run(seed())
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "auth_secret", "audit-test-secret-for-sessions-32chars")
    monkeypatch.setattr(settings, "multi_user_allow_header_fallback", False)
    tokens = {
        name: create_session_token(user_id=uid, secret=settings.auth_secret)
        for name, uid in ids.items()
        if name != "conversation"
    }
    client = TestClient(create_app())  # lifespan не запускаем: БД создана явно.
    try:
        yield client, ids, tokens
    finally:
        client.close()
        asyncio.run(db_session.dispose_database())


@pytest.mark.parametrize("channel", ["system", "chat"])
@pytest.mark.parametrize(
    "credential", ["missing", "invalid", "expired", "inactive", "unknown", "header"]
)
def test_ws_rejects_invalid_session_before_accept(ws_auth_client, monkeypatch, channel, credential):
    client, ids, tokens = ws_auth_client
    headers = {}
    if credential == "invalid":
        client.cookies.set("webchat_session", "broken")
    elif credential == "expired":
        client.cookies.set("webchat_session", tokens["owner"])
        monkeypatch.setattr(settings, "auth_session_max_age_sec", -1)
    elif credential == "inactive":
        client.cookies.set("webchat_session", tokens["inactive"])
    elif credential == "unknown":
        client.cookies.set(
            "webchat_session",
            create_session_token(user_id=uuid.uuid4(), secret=settings.auth_secret),
        )
    elif credential == "header":
        monkeypatch.setattr(settings, "multi_user_allow_header_fallback", True)
        headers["X-Web-Chat-User"] = "owner"
    path = "/ws/events" if channel == "system" else "/ws/" + str(ids["conversation"])
    with pytest.raises(WebSocketDisconnect) as error:
        with client.websocket_connect(path, headers=headers) as ws:
            pytest.fail("Invalid session was accepted: " + str(ws.receive_json()))
    assert error.value.code == 1008


@pytest.mark.parametrize("channel", ["system", "chat"])
def test_ws_owner_session_connects_and_pings(ws_auth_client, channel):
    client, ids, tokens = ws_auth_client
    client.cookies.set("webchat_session", tokens["owner"])
    path = "/ws/events" if channel == "system" else "/ws/" + str(ids["conversation"])
    with client.websocket_connect(path) as ws:
        assert ws.receive_json()["type"] == "connected"
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"


def test_ws_other_user_cannot_open_owner_conversation(ws_auth_client):
    client, ids, tokens = ws_auth_client
    client.cookies.set("webchat_session", tokens["other"])
    with pytest.raises(WebSocketDisconnect) as error:
        with client.websocket_connect("/ws/" + str(ids["conversation"])) as ws:
            pytest.fail("Other user accepted: " + str(ws.receive_json()))
    assert error.value.code == 1008


@pytest.mark.parametrize("channel", ["system", "chat"])
def test_ws_without_auth_keeps_public_mode(ws_auth_client, monkeypatch, channel):
    client, ids, _ = ws_auth_client
    monkeypatch.setattr(settings, "auth_enabled", False)
    monkeypatch.setattr(settings, "multi_user_enabled", False)
    path = "/ws/events" if channel == "system" else "/ws/" + str(ids["conversation"])
    with client.websocket_connect(path) as ws:
        assert ws.receive_json()["type"] == "connected"
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"


def test_ws_legacy_header_works_without_auth(ws_auth_client, monkeypatch):
    client, ids, _ = ws_auth_client
    monkeypatch.setattr(settings, "auth_enabled", False)
    monkeypatch.setattr(settings, "multi_user_enabled", True)
    with client.websocket_connect(
        "/ws/" + str(ids["conversation"]), headers={"X-Web-Chat-User": "owner"}
    ) as ws:
        assert ws.receive_json()["type"] == "connected"
