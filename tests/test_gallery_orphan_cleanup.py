"""P2.4: очистка orphan-файлов в data/generated/."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from httpx import AsyncClient

from app.integrations import media_utils
from app.services.gallery_service import cleanup_orphan_generated_on_disk


@pytest.fixture
def isolated_generated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    gen = tmp_path / "generated"
    thumbs = gen / "thumbs"
    gen.mkdir()
    thumbs.mkdir()
    import app.services.gallery_service as gallery_mod

    monkeypatch.setattr(media_utils, "GENERATED_ROOT", gen)
    monkeypatch.setattr(media_utils, "GENERATED_THUMB_ROOT", thumbs)
    monkeypatch.setattr(gallery_mod, "GENERATED_ROOT", gen)
    monkeypatch.setattr(gallery_mod, "GENERATED_THUMB_ROOT", thumbs)
    return gen


@pytest.mark.asyncio
async def test_orphan_cleanup_dry_run_skips_young_files(
    client: AsyncClient,
    isolated_generated: Path,
) -> None:
    orphan = isolated_generated / "orphan.png"
    orphan.write_bytes(b"\x89PNG\r\n\x1a\n")
    from app.db import session as db_session

    async with db_session.async_session_factory() as session:
        stats = await cleanup_orphan_generated_on_disk(
            session,
            dry_run=True,
            min_age_hours=24,
        )
    assert stats["dry_run"] is True
    assert "orphan.png" not in stats["candidates"]


@pytest.mark.asyncio
async def test_orphan_cleanup_deletes_old_unclaimed(
    client: AsyncClient,
    isolated_generated: Path,
) -> None:
    old = isolated_generated / "stale.png"
    old.write_bytes(b"\x89PNG\r\n\x1a\n")
    old_time = time.time() - 48 * 3600
    import os

    os.utime(old, (old_time, old_time))

    from app.db import session as db_session

    async with db_session.async_session_factory() as session:
        stats = await cleanup_orphan_generated_on_disk(
            session,
            dry_run=False,
            min_age_hours=1,
        )
        await session.commit()
    assert stats["deleted"] == 1
    assert not old.exists()


@pytest.mark.asyncio
async def test_orphan_cleanup_deletes_sd_name_with_spaces(
    client: AsyncClient,
    isolated_generated: Path,
) -> None:
    """SD-имена с пробелами: safe_filename ломал delete — файл оставался сиротой."""
    import os

    name = "06-24 13-05 7844f - 3191087996.png"
    old = isolated_generated / name
    old.write_bytes(b"\x89PNG\r\n\x1a\n")
    thumb = isolated_generated / "thumbs" / "06-24 13-05 7844f - 3191087996.webp"
    thumb.write_bytes(b"RIFF....WEBP")
    old_time = time.time() - 48 * 3600
    os.utime(old, (old_time, old_time))
    os.utime(thumb, (old_time, old_time))

    from app.db import session as db_session

    async with db_session.async_session_factory() as session:
        stats = await cleanup_orphan_generated_on_disk(
            session,
            dry_run=False,
            min_age_hours=1,
        )
        await session.commit()
    assert stats["deleted"] == 1
    assert name in stats["candidates"]
    assert not old.exists()
    assert not thumb.exists()


@pytest.mark.asyncio
async def test_orphan_cleanup_api(admin_client: AsyncClient, isolated_generated: Path) -> None:
    old = isolated_generated / "api_orphan.png"
    old.write_bytes(b"x")
    old_time = time.time() - 48 * 3600
    import os

    os.utime(old, (old_time, old_time))

    preview = await admin_client.post("/api/gallery/cleanup-orphans", params={"dry_run": True})
    assert preview.status_code == 200
    body = preview.json()
    assert "api_orphan.png" in body["disk"]["candidates"]

    done = await admin_client.post(
        "/api/gallery/cleanup-orphans",
        params={"dry_run": False, "min_age_hours": 1},
    )
    assert done.status_code == 200
    assert done.json()["disk"]["deleted"] >= 1
    assert not old.exists()


@pytest.mark.asyncio
async def test_db_orphan_sweep_finds_asset_beyond_2000_and_keeps_favorite(
    client: AsyncClient,
) -> None:
    import uuid
    from datetime import UTC, datetime, timedelta

    from app.db import session as db_session
    from app.db.models import MediaAsset, MediaFavorite
    from app.services.gallery_service import cleanup_orphan_media_assets

    now = datetime.now(UTC)
    old = now - timedelta(days=3)
    orphan_id = uuid.UUID(int=9001)
    favorite_id = uuid.UUID(int=9002)
    assets = [
        MediaAsset(
            id=uuid.UUID(int=index + 1),
            mime_type="image/png",
            data=b"x",
            original_name=f"recent-{index}.png",
            gallery_kind="generation",
            created_at=now,
        )
        for index in range(2005)
    ]
    assets.extend([
        MediaAsset(
            id=orphan_id,
            mime_type="image/png",
            data=b"old",
            original_name="old-orphan.png",
            gallery_kind="generation",
            created_at=old,
        ),
        MediaAsset(
            id=favorite_id,
            mime_type="image/png",
            data=b"fav",
            original_name="old-favorite.png",
            gallery_kind="generation",
            created_at=old,
        ),
    ])
    async with db_session.async_session_factory() as session:
        session.add_all(assets)
        session.add(
            MediaFavorite(
                media_source="db",
                media_id=str(favorite_id),
                user_id=None,
            )
        )
        await session.commit()
    async with db_session.async_session_factory() as session:
        stats = await cleanup_orphan_media_assets(
            session, dry_run=True, min_age_hours=1, dedup=False
        )
    candidates = set(stats["candidates"])
    assert str(orphan_id) in candidates
    assert str(favorite_id) not in candidates
    assert stats["would_delete"] == 1
