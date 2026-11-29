"""Тесты хранения изображений в БД."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

from app.db import session as db_session
from app.db.repositories import MediaAssetRepository
from app.services.media_service import MediaService
from tests.helpers import api_create_conversation

# 1×1 PNG
_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
)


@pytest.mark.asyncio
async def test_media_asset_serve(client: AsyncClient, test_conv_title: str) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    cid = uuid.UUID(conv["id"])

    async with db_session.async_session_factory() as session:
        media = MediaService(session)
        asset = await media.create_from_bytes(
            _PNG,
            "image/png",
            conversation_id=cid,
        )
        await session.commit()
        aid = asset.id

    r = await client.get(f"/media/asset/{aid}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/png")
    assert r.content == _PNG

    thumb = await client.get(f"/media/asset/{aid}/thumb")
    assert thumb.status_code == 200
    assert thumb.headers["content-type"].startswith("image/webp")

    preview = await client.get(f"/media/asset/{aid}/preview")
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("image/webp")
    assert len(preview.content) <= len(thumb.content)


@pytest.mark.asyncio
async def test_upload_image_stored_in_db(client: AsyncClient, test_conv_title: str) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    cid = conv["id"]

    files = {"files": ("test.png", _PNG, "image/png")}
    up = await client.post(
        f"/api/upload?conversation_id={cid}",
        files=files,
    )
    assert up.status_code == 200
    att = up.json()["attachments"][0]
    assert att["preview_url"].endswith("/thumb")

    import re

    m = re.search(r"/media/asset/([0-9a-f-]{36})", att["preview_url"], re.I)
    assert m is not None
    asset_id = uuid.UUID(m.group(1))
    async with db_session.async_session_factory() as session:
        repo = MediaAssetRepository(session)
        asset = await repo.get_by_id(asset_id)
        assert asset is not None
        assert asset.data == _PNG


@pytest.mark.asyncio
async def test_attach_existing_media_asset_without_reupload(
    client: AsyncClient,
    test_conv_title: str,
) -> None:
    """Галерейное изображение прикрепляется ссылкой к черновику без копии BLOB."""
    conv = await api_create_conversation(client, test_conv_title)
    cid = uuid.UUID(conv["id"])

    async with db_session.async_session_factory() as session:
        asset = await MediaService(session).create_from_bytes(
            _PNG,
            "image/png",
            original_name="generated.png",
        )
        await session.commit()
        aid = asset.id

    response = await client.post(
        "/api/upload/from-asset",
        json={"asset_id": str(aid), "conversation_id": str(cid), "draft_id": "draft-1"},
    )
    assert response.status_code == 200
    attachment = response.json()["attachments"][0]
    assert attachment["original_name"] == "generated.png"
    assert f"/media/asset/{aid}" in attachment["preview_url"]

    async with db_session.async_session_factory() as session:
        from app.db.repositories import AttachmentRepository, MediaAssetRepository

        linked = await AttachmentRepository(session).get_by_id(uuid.UUID(attachment["id"]))
        stored_asset = await MediaAssetRepository(session).get_by_id(aid)
        assert linked is not None and linked.media_asset_id == aid
        assert linked.draft_id == "draft-1"
        assert stored_asset is not None and stored_asset.data == _PNG


@pytest.mark.asyncio
async def test_media_asset_parameters_are_available_to_lightbox(client: AsyncClient) -> None:
    """Параметры SD возвращаются отдельным endpoint для карточки lightbox."""
    async with db_session.async_session_factory() as session:
        asset = await MediaService(session).create_from_bytes(_PNG, "image/png")
        asset.sd_prompt = "cinematic scene"
        asset.sd_negative = "blur"
        asset.sd_params = "Steps: 20, Sampler: Euler, CFG scale: 7, Seed: 123, Model: demo"
        await session.commit()
        asset_id = asset.id

    response = await client.get(f"/media/asset/{asset_id}/parameters")
    assert response.status_code == 200
    data = response.json()
    assert data["prompt"] == "cinematic scene"
    assert data["negative_prompt"] == "blur"
    assert data["seed"] == "123"
    assert data["steps"] == "20"
    assert data["sampler"] == "Euler"


@pytest.mark.asyncio
async def test_list_messages_imports_legacy_generated_to_db(
    client: AsyncClient,
    test_conv_title: str,
) -> None:
    """GET /messages импортирует legacy /media/generated в БД и сохраняет asset URL."""

    from app.db.models import MessageRole
    from app.db.repositories import ConversationRepository, MessageRepository
    from app.integrations.media_utils import GENERATED_ROOT, generated_media_url

    conv = await api_create_conversation(client, test_conv_title)
    cid = uuid.UUID(conv["id"])

    filename = f"test_legacy_{uuid.uuid4().hex[:8]}.png"
    path = GENERATED_ROOT / filename
    path.write_bytes(_PNG)
    legacy_url = generated_media_url(filename)

    async with db_session.async_session_factory() as session:
        conv_repo = ConversationRepository(session)
        conversation = await conv_repo.get_by_id(cid)
        assert conversation is not None
        msg_repo = MessageRepository(session)
        await msg_repo.create(
            conversation_id=cid,
            role=MessageRole.ASSISTANT,
            content_text=f"Картинка:\n\n![test]({legacy_url})",
            content_json={"images": [legacy_url]},
        )
        await session.commit()

    listed = await client.get(f"/api/conversations/{cid}/messages")
    assert listed.status_code == 200
    msgs = listed.json()
    assert len(msgs) == 1
    m = msgs[0]
    assert m["content_json"]["images"]
    assert m["content_json"]["images"][0].startswith("/media/asset/")
    assert m["content_json"]["image_asset_ids"]
    assert "![test]" not in (m["content_text"] or "")
    assert m["content_text"].strip() == "Картинка:"

    asset_id = uuid.UUID(m["content_json"]["image_asset_ids"][0])
    r = await client.get(f"/media/asset/{asset_id}")
    assert r.status_code == 200
    assert r.content == _PNG

    async with db_session.async_session_factory() as session:
        repo = MediaAssetRepository(session)
        asset = await repo.get_by_id(asset_id)
        assert asset is not None

    path.unlink(missing_ok=True)
