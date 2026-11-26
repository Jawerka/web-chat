"""Исходник SD удаляется только после внешнего commit (016/US1)."""

from pathlib import Path

import pytest
from sqlalchemy import event, text

from app.db.repositories import MediaAssetRepository
from app.services.media_registry import MediaRegistry
from app.services.media_service import MediaService
from tests.helpers import minimal_valid_png_bytes


@pytest.fixture(params=["service", "registry"])
def generated_case(request, tmp_path, monkeypatch):
    gen = tmp_path / "generated"
    gen.mkdir()
    (gen / "thumbs").mkdir()
    for module in [
        "app.services.media_service",
        "app.services.media_registry",
        "app.integrations.media_utils",
    ]:
        monkeypatch.setattr(module + ".GENERATED_ROOT", gen)
    original = minimal_valid_png_bytes()

    def image(name="sd-audit.png"):
        path = gen / name
        path.write_bytes(original)
        thumbs = [gen / "thumbs" / (path.stem + suffix) for suffix in [".webp", ".jpg"]]
        for thumb in thumbs:
            thumb.write_bytes(b"old-thumb")
        return path, thumbs

    async def ingest(session, path):
        if request.param == "service":
            urls, _, ids = await MediaService(session).ingest_sd_output_files(
                "URL: /media/generated/" + path.name
            )
            assert len(urls) == len(ids) == 1
            return ids[0]
        result = await MediaRegistry(session).register_from_generated_file(path)
        assert result is not None
        return result.id

    return image, ingest, original


async def test_source_waits_for_commit(isolated_session_factory, generated_case):
    image, ingest, original = generated_case
    path, thumbs = image()
    async with isolated_session_factory() as session:
        aid = await ingest(session, path)
        assert path.read_bytes() == original
        assert all(p.exists() for p in thumbs)
        await session.commit()
    assert not path.exists()
    assert not any(p.exists() for p in thumbs)
    async with isolated_session_factory() as reader:
        assert (await MediaAssetRepository(reader).get_by_id(aid)).data == original


async def test_rollback_keeps_source(isolated_session_factory, generated_case):
    image, ingest, original = generated_case
    path, thumbs = image()
    async with isolated_session_factory() as session:
        aid = await ingest(session, path)
        await session.rollback()
    assert path.read_bytes() == original
    assert all(p.exists() for p in thumbs)
    async with isolated_session_factory() as reader:
        assert await MediaAssetRepository(reader).get_by_id(aid) is None


async def test_failed_commit_keeps_source(isolated_session_factory, generated_case):
    image, ingest, original = generated_case
    path, _ = image()
    async with isolated_session_factory() as session:
        aid = await ingest(session, path)

        def fail_commit(_):
            raise RuntimeError("injected commit failure")

        event.listen(session.sync_session, "before_commit", fail_commit, once=True)
        with pytest.raises(RuntimeError, match="injected"):
            await session.commit()
        await session.rollback()
    assert path.read_bytes() == original
    async with isolated_session_factory() as reader:
        assert await MediaAssetRepository(reader).get_by_id(aid) is None


async def test_close_and_reuse_does_not_delete_rolled_back_source(
    isolated_session_factory, generated_case
):
    image, ingest, original = generated_case
    path, _ = image()
    session = isolated_session_factory()
    try:
        await ingest(session, path)
        await session.close()
        await session.execute(text("SELECT 1"))
        await session.commit()
        assert path.read_bytes() == original
    finally:
        await session.close()


async def test_savepoint_commit_does_not_delete_before_outer_commit(
    isolated_session_factory, generated_case
):
    image, ingest, original = generated_case
    path, _ = image()
    async with isolated_session_factory() as session:
        await session.execute(text("UPDATE presets SET name=name"))
        savepoint = await session.begin_nested()
        aid = await ingest(session, path)
        await savepoint.commit()
        assert path.read_bytes() == original
        await session.rollback()
    assert path.read_bytes() == original
    async with isolated_session_factory() as reader:
        assert await MediaAssetRepository(reader).get_by_id(aid) is None


async def test_savepoint_rollback_preserves_inner_source_only(
    isolated_session_factory, generated_case
):
    image, ingest, original = generated_case
    parent, _ = image("parent.png")
    child, _ = image("child.png")
    async with isolated_session_factory() as session:
        parent_id = await ingest(session, parent)
        nested = await session.begin_nested()
        child_id = await ingest(session, child)
        await nested.rollback()
        await session.commit()
    assert not parent.exists()
    assert child.read_bytes() == original
    async with isolated_session_factory() as reader:
        assert await MediaAssetRepository(reader).get_by_id(parent_id) is not None
        assert await MediaAssetRepository(reader).get_by_id(child_id) is None


async def test_replaced_source_is_not_deleted(isolated_session_factory, generated_case):
    image, ingest, _ = generated_case
    path, thumbs = image()
    async with isolated_session_factory() as session:
        await ingest(session, path)
        path.write_bytes(b"new-source-version")
        await session.commit()
    assert path.read_bytes() == b"new-source-version"
    assert all(p.exists() for p in thumbs)


async def test_cleanup_failure_does_not_fail_durable_commit(
    isolated_session_factory, generated_case, monkeypatch
):
    image, ingest, original = generated_case
    path, _ = image()
    unlink = Path.unlink

    def denied(self, *args, **kwargs):
        if self == path:
            raise PermissionError("injected unlink failure")
        return unlink(self, *args, **kwargs)

    async with isolated_session_factory() as session:
        aid = await ingest(session, path)
        monkeypatch.setattr(Path, "unlink", denied)
        await session.commit()
    assert path.read_bytes() == original
    async with isolated_session_factory() as reader:
        assert (await MediaAssetRepository(reader).get_by_id(aid)).data == original
