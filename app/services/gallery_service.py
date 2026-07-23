"""
Список изображений для REST и страницы /gallery: БД (MediaAsset) + локальные файлы.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import Message
from app.db.models import GalleryKind
from app.db.repositories import GalleryAssetMeta, MediaFavoriteRepository, MessageRepository
from app.services.gallery_owner import resolve_gallery_owner_id
from app.services.request_user import RequestUser
from app.services.media_reference_index import collect_referenced_asset_ids
from app.services.media_registry import MediaRegistry
from app.integrations.media_utils import asset_media_url, generated_media_url
from app.services.message_builder import strip_markdown_images

from app.integrations.media_utils import (
    GENERATED_ROOT,
    GENERATED_THUMB_ROOT,
    asset_media_url,
    generated_media_url,
    generated_thumb_url,
    is_image_mime,
    safe_generated_filename,
)

logger = logging.getLogger(__name__)

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

# Максимум карточек в UI галереи (/api/gallery, /gallery).
GALLERY_MAX_LIMIT = 1000


@dataclass(slots=True)
class GalleryItem:
    """Один элемент галереи."""

    id: str
    filename: str
    url: str
    thumb_url: str
    size_kb: float
    mtime: float
    source: str = "disk"  # "db" | "disk"
    is_favorite: bool = False
    favorite_at: float | None = None
    has_metadata: bool = False

    def to_api_dict(self) -> dict:
        return {
            "id": self.id,
            "filename": self.filename,
            "url": self.url,
            "thumb_url": self.thumb_url,
            "size_kb": self.size_kb,
            "mtime": self.mtime,
            "source": self.source,
            "is_favorite": self.is_favorite,
            "favorite_at": self.favorite_at,
            "has_metadata": self.has_metadata,
        }


def _item_from_gallery_meta(meta: GalleryAssetMeta) -> GalleryItem:
    """Элемент галереи из метаданных MediaAsset (без BLOB)."""
    name = meta.original_name or f"{meta.id}.png"
    url = asset_media_url(meta.id)
    thumb = f"/media/asset/{meta.id}/thumb" if meta.has_thumb else url
    return GalleryItem(
        id=str(meta.id),
        filename=name,
        url=url,
        thumb_url=thumb,
        size_kb=round(meta.size_bytes / 1024, 1),
        mtime=meta.created_at.timestamp(),
        source="db",
        has_metadata=meta.has_metadata,
    )


def _list_local_generated_images(limit: int) -> list[GalleryItem]:
    """Файлы в data/generated/, ещё не перенесённые в БД."""
    if not GENERATED_ROOT.is_dir():
        return []

    paths = [
        p for p in GENERATED_ROOT.iterdir() if p.is_file() and p.suffix.lower() in _IMAGE_SUFFIXES
    ]
    paths.sort(key=lambda p: p.stat().st_mtime, reverse=True)

    items: list[GalleryItem] = []
    for path in paths[:limit]:
        thumb = generated_media_url(path.name)
        for ext in (".webp", ".jpg"):
            thumb_name = path.stem + ext
            thumb_path = GENERATED_THUMB_ROOT / thumb_name
            if thumb_path.is_file():
                thumb = generated_thumb_url(thumb_name)
                break
        stat = path.stat()
        items.append(
            GalleryItem(
                id=path.name,
                filename=path.name,
                url=generated_media_url(path.name),
                thumb_url=thumb,
                size_kb=round(stat.st_size / 1024, 1),
                mtime=stat.st_mtime,
                source="disk",
                has_metadata=path.suffix.lower() == ".png",
            )
        )
    return items


async def list_gallery_images(
    session: AsyncSession,
    limit: int = GALLERY_MAX_LIMIT,
    *,
    request_user: RequestUser | None = None,
) -> list[GalleryItem]:
    """
    Объединённая галерея: MediaAsset в SQLite + оставшиеся файлы на диске.

    Дедупликация: если в БД есть asset с original_name как у локального файла,
    показываем только запись из БД.
    """
    limit = max(1, min(GALLERY_MAX_LIMIT, int(limit)))
    owner_id = await resolve_gallery_owner_id(session, request_user)
    registry = MediaRegistry(session)
    db_assets = await registry.list_gallery_metadata(
        limit=limit * 2,
        owner_user_id=owner_id,
        gallery_kinds=(GalleryKind.GENERATION.value,),
    )

    db_items = [_item_from_gallery_meta(a) for a in db_assets if is_image_mime(a.mime_type)]
    ingested_names = {(a.original_name or "").lower() for a in db_assets if a.original_name}

    local_items: list[GalleryItem] = []
    for item in _list_local_generated_images(limit=limit * 2):
        if MediaRegistry.disk_filename_claimed_by_db(item.filename, ingested_names):
            continue
        local_items.append(item)

    fav_repo = MediaFavoriteRepository(session)
    favorite_map = await fav_repo.favorite_map(owner_id)

    merged = db_items + local_items
    for item in merged:
        key = f"{item.source}:{item.id}"
        fav_dt = favorite_map.get(key)
        if fav_dt is not None:
            item.is_favorite = True
            item.favorite_at = fav_dt.timestamp()
    merged.sort(
        key=lambda x: (
            1 if x.is_favorite else 0,
            x.favorite_at or 0.0,
            x.mtime,
        ),
        reverse=True,
    )
    return merged[:limit]


def list_generated_images(limit: int = 50) -> list[GalleryItem]:
    """Только локальные файлы (для sync/MCP без сессии БД)."""
    return _list_local_generated_images(limit=limit)


def _url_variants_for_asset(asset_id: uuid.UUID) -> set[str]:
    """Все варианты URL одного MediaAsset для поиска в сообщениях."""
    path = asset_media_url(asset_id)
    aid = str(asset_id)
    variants = {
        path,
        f"/media/asset/{aid}",
        f"/media/asset/{aid}/thumb",
        f"/media/asset/{aid}/preview",
        f"/media/asset/{aid}/llm",
        aid,
        aid.replace("-", ""),
    }
    return variants


def _url_variants_for_generated(filename: str) -> set[str]:
    safe = filename
    path = generated_media_url(safe)
    stem = Path(safe).stem
    variants = {
        path,
        f"/media/generated/{safe}",
        f"/media/generated/thumbs/{stem}.webp",
        f"/media/generated/thumbs/{stem}.jpg",
        safe,
        stem,
    }
    return variants


def _strip_urls_from_message(
    message: Message,
    needles: set[str],
) -> bool:
    """Убрать ссылки на удалённое изображение из content_json и текста."""
    changed = False
    cj: dict[str, Any] = dict(message.content_json) if isinstance(message.content_json, dict) else {}

    def _matches(value: str) -> bool:
        if not value:
            return False
        return any(n in value for n in needles)

    images = list(cj.get("images") or [])
    new_images = [u for u in images if not _matches(str(u))]
    if new_images != images:
        cj["images"] = new_images
        changed = True

    asset_ids = list(cj.get("image_asset_ids") or [])
    new_aids = [a for a in asset_ids if not _matches(str(a))]
    if new_aids != asset_ids:
        cj["image_asset_ids"] = new_aids
        changed = True

    parts = cj.get("parts")
    if isinstance(parts, list):
        new_parts = []
        for part in parts:
            p = dict(part)
            if p.get("type") == "image_url":
                url = (p.get("image_url") or {}).get("url", "")
                if _matches(str(url)) or _matches(str(p.get("asset_id", ""))):
                    changed = True
                    continue
            new_parts.append(p)
        if changed:
            cj["parts"] = new_parts

    new_text = message.content_text or ""
    if new_text and _matches(new_text):
        for needle in sorted(needles, key=len, reverse=True):
            new_text = new_text.replace(needle, "")
        new_text = strip_markdown_images(new_text)
        changed = True

    if changed:
        message.content_text = new_text
        message.content_json = cj
    return changed


async def purge_asset_from_messages(session: AsyncSession, asset_id: uuid.UUID) -> int:
    """Удалить упоминания asset из всех сообщений."""
    needles = _url_variants_for_asset(asset_id)
    return await _purge_messages_by_needles(session, needles)


async def purge_generated_from_messages(session: AsyncSession, filename: str) -> int:
    """Удалить упоминания generated-файла из всех сообщений."""
    needles = _url_variants_for_generated(filename)
    return await _purge_messages_by_needles(session, needles)


async def _purge_messages_by_needles(session: AsyncSession, needles: set[str]) -> int:
    if not needles:
        return 0
    msg_repo = MessageRepository(session)
    updated = 0
    fragment = max(needles, key=len)[:80]
    candidates = await msg_repo.find_messages_containing(fragment, limit=500)
    for message in candidates:
        if _strip_urls_from_message(message, needles):
            await msg_repo.update_content(
                message,
                content_text=message.content_text or "",
                content_json=message.content_json,
            )
            updated += 1
    if updated:
        logger.info("Очищены ссылки на медиа в %d сообщении(ях)", updated)
    return updated


async def delete_gallery_asset(session: AsyncSession, asset_id: uuid.UUID) -> None:
    """Удалить изображение из БД."""
    registry = MediaRegistry(session)
    await registry.delete_asset(asset_id)


def _eligible_for_orphan_media_cleanup(meta: GalleryAssetMeta) -> bool:
    """
    Можно ли рассматривать asset для автоматической orphan-очистки.

    gallery_kind=upload (/gallery/uploads) — намеренное долгосрочное хранилище;
    записи не ссылаются из messages, но удалять их автоматически нельзя
    (web-chat-cleanup.timer / run_cleanup).
    """
    return meta.gallery_kind != GalleryKind.UPLOAD.value


async def cleanup_gallery_orphans(
    session: AsyncSession,
    *,
    dry_run: bool = False,
    min_age_hours: float | None = None,
    purge_messages: bool = False,
    dedup_db: bool = True,
) -> dict[str, Any]:
    """Очистка orphan на диске и в MediaAsset (неиспользуемые + дедуп; upload не трогаем)."""
    disk = await cleanup_orphan_generated_on_disk(
        session,
        dry_run=dry_run,
        min_age_hours=min_age_hours,
    )
    db = await cleanup_orphan_media_assets(
        session,
        dry_run=dry_run,
        min_age_hours=min_age_hours,
        purge_messages=purge_messages,
        dedup=dedup_db,
    )
    return {"dry_run": dry_run, "disk": disk, "db": db}


async def cleanup_orphan_media_assets(
    session: AsyncSession,
    *,
    dry_run: bool = False,
    min_age_hours: float | None = None,
    purge_messages: bool = False,
    dedup: bool = True,
) -> dict[str, Any]:
    """
    Удалить MediaAsset без ссылок в messages/attachments и дубликаты по имени+размеру.

    Дубликаты: при одинаковых ``original_name`` и ``size_bytes`` остаётся самый новый
    или тот, на который есть ссылки.

    ``gallery_kind=upload`` исключается полностью — см. ``_eligible_for_orphan_media_cleanup``.
    """
    age_h = min_age_hours if min_age_hours is not None else settings.orphan_media_min_age_hours
    cutoff_dt = datetime.now(UTC) - timedelta(hours=max(0.0, age_h))

    def _asset_age_ok(created_at: datetime) -> bool:
        """True если asset старше min_age (сравнение в UTC)."""
        ts = created_at
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        else:
            ts = ts.astimezone(UTC)
        return ts < cutoff_dt

    registry = MediaRegistry(session)
    all_metas = await registry.list_gallery_metadata(limit=GALLERY_MAX_LIMIT * 2)
    # upload-галерея: без срока хранения, только ручное DELETE через API.
    metas = [m for m in all_metas if _eligible_for_orphan_media_cleanup(m)]
    referenced = await collect_referenced_asset_ids(session)

    group_sizes: dict[tuple[str, int], int] = {}
    for meta in metas:
        name_key = (meta.original_name or "").strip().lower()
        if not name_key:
            continue
        key = (name_key, meta.size_bytes)
        group_sizes[key] = group_sizes.get(key, 0) + 1

    newest_by_key: dict[tuple[str, int], uuid.UUID] = {}
    for meta in metas:
        name_key = (meta.original_name or "").strip().lower()
        if not name_key:
            continue
        key = (name_key, meta.size_bytes)
        if group_sizes.get(key, 0) < 2:
            continue
        prev_id = newest_by_key.get(key)
        if prev_id is None:
            newest_by_key[key] = meta.id
            continue
        prev = next(m for m in metas if m.id == prev_id)
        if meta.created_at > prev.created_at:
            newest_by_key[key] = meta.id

    to_delete_set: set[uuid.UUID] = set()
    deduped_ids: list[uuid.UUID] = []
    dedup_keepers: set[uuid.UUID] = set()

    if dedup:
        groups: dict[tuple[str, int], list[GalleryAssetMeta]] = {}
        for meta in metas:
            name_key = (meta.original_name or "").strip().lower()
            if not name_key:
                continue
            groups.setdefault((name_key, meta.size_bytes), []).append(meta)
        for group in groups.values():
            if len(group) < 2:
                continue
            ordered = sorted(group, key=lambda m: m.created_at, reverse=True)
            keeper = next((m for m in ordered if m.id in referenced), ordered[0])
            dedup_keepers.add(keeper.id)
            for meta in ordered:
                if meta.id == keeper.id:
                    continue
                if meta.id in referenced:
                    continue
                if not _asset_age_ok(meta.created_at):
                    continue
                to_delete_set.add(meta.id)
                deduped_ids.append(meta.id)

    for meta in metas:
        if meta.id in referenced:
            continue
        if meta.id in dedup_keepers:
            continue
        name_key = (meta.original_name or "").strip().lower()
        if name_key and group_sizes.get((name_key, meta.size_bytes), 0) >= 2:
            if newest_by_key.get((name_key, meta.size_bytes)) == meta.id:
                continue
        if meta.id in to_delete_set:
            continue
        if not _asset_age_ok(meta.created_at):
            continue
        to_delete_set.add(meta.id)

    to_delete = list(to_delete_set)
    candidate_ids = [str(aid) for aid in to_delete]

    if dry_run:
        return {
            "dry_run": True,
            "candidates": candidate_ids,
            "would_delete": len(candidate_ids),
            "dedup_candidates": [str(aid) for aid in deduped_ids],
        }

    deleted = 0
    messages_purged = 0
    for asset_id in to_delete:
        if purge_messages:
            messages_purged += await purge_asset_from_messages(session, asset_id)
        try:
            await delete_gallery_asset(session, asset_id)
            deleted += 1
        except FileNotFoundError:
            continue

    if deleted:
        logger.info(
            "orphan cleanup DB: удалено %d assets (dedup=%d, min_age=%.1f ч)",
            deleted,
            len(deduped_ids),
            age_h,
        )
    return {
        "dry_run": False,
        "deleted": deleted,
        "deduped": len(deduped_ids),
        "candidates": candidate_ids,
        "messages_purged": messages_purged,
    }


async def cleanup_orphan_generated_on_disk(
    session: AsyncSession,
    *,
    dry_run: bool = False,
    min_age_hours: float | None = None,
) -> dict[str, Any]:
    """
    Удалить файлы в ``data/generated/``, не представленные MediaAsset (по original_name).

    Файлы моложе ``min_age_hours`` не трогаются (защита от гонки с ingest).
    """
    age_h = min_age_hours if min_age_hours is not None else settings.orphan_generated_min_age_hours
    cutoff = time.time() - max(0.0, age_h) * 3600.0

    registry = MediaRegistry(session)
    db_assets = await registry.list_gallery_metadata(limit=GALLERY_MAX_LIMIT * 2)
    ingested_names = {(a.original_name or "").lower() for a in db_assets if a.original_name}

    candidates: list[str] = []
    for path in _list_orphan_generated_paths(ingested_names, cutoff=cutoff):
        candidates.append(path.name)

    if dry_run:
        return {
            "dry_run": True,
            "candidates": candidates,
            "would_delete": len(candidates),
            "deleted": 0,
        }

    deleted = 0
    for name in candidates:
        try:
            delete_gallery_disk_file(name)
            deleted += 1
        except FileNotFoundError:
            continue
        except ValueError as exc:
            logger.warning("orphan cleanup: пропуск %s: %s", name, exc)

    if deleted:
        logger.info(
            "orphan cleanup: удалено %d файлов из generated/ (min_age=%.1f ч)",
            deleted,
            age_h,
        )
    return {"dry_run": False, "deleted": deleted, "candidates": candidates}


def _list_orphan_generated_paths(
    ingested_names: set[str],
    *,
    cutoff: float,
) -> list[Path]:
    """Локальные изображения на диске, не закреплённые в БД и старше cutoff (mtime)."""
    if not GENERATED_ROOT.is_dir():
        return []
    out: list[Path] = []
    for path in GENERATED_ROOT.iterdir():
        if not path.is_file() or path.suffix.lower() not in _IMAGE_SUFFIXES:
            continue
        if MediaRegistry.disk_filename_claimed_by_db(path.name, ingested_names):
            continue
        try:
            if path.stat().st_mtime >= cutoff:
                continue
        except OSError:
            continue
        out.append(path)
    return out


async def purge_all_gallery(
    session: AsyncSession,
    *,
    purge_messages: bool = True,
    limit: int = GALLERY_MAX_LIMIT,
) -> dict[str, int]:
    """
    Удалить все элементы галереи (БД + диск).

    Returns:
        Счётчики deleted_db, deleted_disk, messages_purged.
    """
    items = await list_gallery_images(session, limit=limit)
    deleted_db = 0
    deleted_disk = 0
    messages_purged = 0

    for item in items:
        if item.source == "db":
            try:
                asset_id = uuid.UUID(item.id)
            except ValueError:
                continue
            if purge_messages:
                messages_purged += await purge_asset_from_messages(session, asset_id)
            await delete_gallery_asset(session, asset_id)
            deleted_db += 1
        else:
            if purge_messages:
                messages_purged += await purge_generated_from_messages(session, item.filename)
            delete_gallery_disk_file(item.filename)
            deleted_disk += 1

    logger.info(
        "Галерея очищена: db=%d disk=%d purge_messages=%s",
        deleted_db,
        deleted_disk,
        purge_messages,
    )
    return {
        "deleted_db": deleted_db,
        "deleted_disk": deleted_disk,
        "total": deleted_db + deleted_disk,
        "messages_purged": messages_purged,
    }


def delete_gallery_disk_file(filename: str) -> None:
    """Удалить файл из data/generated/ и миниатюру."""
    safe = safe_generated_filename(filename)
    if not safe:
        raise ValueError("Недопустимое имя файла")
    path = GENERATED_ROOT / safe
    if not path.is_file():
        raise FileNotFoundError(safe)
    path.unlink()
    stem = Path(safe).stem
    for ext in (".webp", ".jpg"):
        (GENERATED_THUMB_ROOT / f"{stem}{ext}").unlink(missing_ok=True)
