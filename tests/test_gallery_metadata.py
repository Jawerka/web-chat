import uuid
from datetime import UTC, datetime

from app.db.repositories import GalleryAssetMeta
from app.services.gallery_service import _item_from_gallery_meta


def test_generated_gallery_metadata_includes_source_conversation() -> None:
    asset_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    meta = GalleryAssetMeta(
        id=asset_id,
        mime_type="image/png",
        original_name="result.png",
        created_at=datetime(2026, 11, 28, tzinfo=UTC),
        size_bytes=4096,
        has_thumb=True,
        conversation_id=conversation_id,
    )

    item = _item_from_gallery_meta(meta)

    assert item.conversation_id == str(conversation_id)
    assert item.to_api_dict()["conversation_id"] == str(conversation_id)
