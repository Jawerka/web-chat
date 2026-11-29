"""Регрессии доступа к документам, выявленные при аудите 035."""
import uuid

import pytest

from app.config import settings
from app.integrations import media_utils
from app.services import attachment_service


@pytest.mark.asyncio
async def test_document_download_checks_conversation_owner(client, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "multi_user_enabled", True)
    monkeypatch.setattr(media_utils, "UPLOAD_ROOT", tmp_path)
    monkeypatch.setattr(attachment_service, "UPLOAD_ROOT", tmp_path)
    owner_headers = {"X-Web-Chat-User": "audit-owner"}
    other_headers = {"X-Web-Chat-User": "audit-other"}
    response = await client.post(
        "/api/conversations", json={"title": "[pytest] document-owner"}, headers=owner_headers,
    )
    conversation_id = uuid.UUID(response.json()["id"])
    upload = await client.post(
        "/api/upload", data={"conversation_id": str(conversation_id)},
        files={"files": ("audit.txt", b"private fixture", "text/plain")}, headers=owner_headers,
    )
    assert upload.status_code == 200
    attachment_id = upload.json()["attachments"][0]["id"]
    url = f"/media/uploads/{attachment_id}/audit.txt"
    owner = await client.get(url, headers=owner_headers)
    assert owner.status_code == 200
    other = await client.get(url, headers=other_headers)
    assert other.status_code == 404


@pytest.mark.asyncio
async def test_unregistered_document_cannot_be_fetched_from_disk(client, monkeypatch, tmp_path):
    monkeypatch.setattr(media_utils, "UPLOAD_ROOT", tmp_path)
    attachment_id = uuid.uuid4()
    directory = tmp_path / str(attachment_id)
    directory.mkdir()
    (directory / "orphan.txt").write_text("orphan fixture")
    response = await client.get(f"/media/uploads/{attachment_id}/orphan.txt")
    assert response.status_code == 404
