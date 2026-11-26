"""Доступ к сообщениям и занятость беседы (015/US2)."""

from __future__ import annotations

import uuid

import pytest

from app.config import settings
from app.db import session as db_session
from app.db.models import MessageRole
from app.db.repositories import (
    AttachmentRepository,
    ConversationRepository,
    MessageRepository,
    PresetRepository,
    UserRepository,
)
from app.security.passwords import LEGACY_HEADER_PASSWORD_HASH
from app.security.session_tokens import create_session_token


@pytest.fixture
async def message_case(client, monkeypatch):
    async with db_session.async_session_factory() as session:
        users = {}
        for login in ["owner", "other"]:
            users[login] = await UserRepository(session).create_user(
                login=login, display_name=login, password_hash=LEGACY_HEADER_PASSWORD_HASH
            )
        preset = await PresetRepository(session).get_default()
        conv = await ConversationRepository(session).create(
            title="[pytest] message-access", preset_id=preset.id, owner_user_id=users["owner"].id
        )
        message = await MessageRepository(session).create(
            conversation_id=conv.id, role=MessageRole.USER, content_text="original"
        )
        attachment = await AttachmentRepository(session).create(
            attachment_id=uuid.uuid4(),
            original_name="audit.txt",
            mime_type="text/plain",
            size_bytes=4,
            storage_path="",
            conversation_id=conv.id,
        )
        attachment.message_id = message.id
        await session.commit()
        cid, mid, aid = conv.id, message.id, attachment.id
        ids = {name: user.id for name, user in users.items()}
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "auth_secret", "audit-test-secret-for-sessions-32chars")
    headers = {
        name: {
            "Cookie": "webchat_session="
            + create_session_token(user_id=uid, secret=settings.auth_secret)
        }
        for name, uid in ids.items()
    }
    return client, cid, mid, aid, headers


async def call(client, cid, mid, operation, headers):
    base = f"/api/conversations/{cid}/messages/{mid}"
    if operation == "attachments":
        return await client.get(base + "/attachments", headers=headers)
    if operation == "patch":
        return await client.patch(base, json={"content_text": "changed"}, headers=headers)
    return await client.delete(base, headers=headers)


@pytest.mark.parametrize("operation", ["attachments", "patch", "delete"])
async def test_other_user_cannot_access_message(message_case, operation, monkeypatch):
    client, cid, mid, aid, headers = message_case
    from app.api.ws_manager import manager

    monkeypatch.setattr(manager, "is_busy", lambda _: True)
    response = await call(client, cid, mid, operation, headers["other"])
    assert response.status_code == 404
    async with db_session.async_session_factory() as session:
        message = await MessageRepository(session).get_by_id(mid)
        assert message.content_text == "original"
        assert (await AttachmentRepository(session).get_by_id(aid)).message_id == mid


@pytest.mark.parametrize("operation", ["patch", "delete"])
async def test_busy_rejects_owner_mutation_without_changes(message_case, operation, monkeypatch):
    client, cid, mid, aid, headers = message_case
    from app.api.ws_manager import manager

    monkeypatch.setattr(manager, "is_busy", lambda candidate: candidate == cid)
    response = await call(client, cid, mid, operation, headers["owner"])
    assert response.status_code == 409
    assert response.json()["detail"] == "Уже выполняется генерация"
    async with db_session.async_session_factory() as session:
        assert (await MessageRepository(session).get_by_id(mid)).content_text == "original"
        assert (await AttachmentRepository(session).get_by_id(aid)).message_id == mid


@pytest.mark.parametrize(
    "operation,expected", [("attachments", 200), ("patch", 200), ("delete", 204)]
)
async def test_owner_can_access_idle_message(message_case, operation, expected):
    client, cid, mid, aid, headers = message_case
    response = await call(client, cid, mid, operation, headers["owner"])
    assert response.status_code == expected, response.text
    if operation == "attachments":
        assert response.json()[0]["id"] == str(aid)
    if operation == "patch":
        assert response.json()["content_text"] == "changed"


async def test_owner_can_read_attachments_while_busy(message_case, monkeypatch):
    client, cid, mid, aid, headers = message_case
    from app.api.ws_manager import manager

    monkeypatch.setattr(manager, "is_busy", lambda _: True)
    response = await call(client, cid, mid, "attachments", headers["owner"])
    assert response.status_code == 200
    assert response.json()[0]["id"] == str(aid)


@pytest.mark.parametrize("operation", ["attachments", "patch", "delete"])
async def test_mismatched_conversation_hides_message(message_case, operation):
    client, cid, mid, _, headers = message_case
    response = await call(client, uuid.uuid4(), mid, operation, headers["owner"])
    assert response.status_code == 404
