"""Удаление промежуточных изображений только после внешнего commit."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from os import stat_result
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, SessionTransaction

logger = logging.getLogger(__name__)
_QUEUE = "web_chat_generated_cleanup"
_INSTALLED = "web_chat_generated_cleanup_installed"


def _version(stat: stat_result) -> tuple[int, int, int, int, int]:
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


@dataclass(frozen=True)
class _PendingCleanup:
    transaction: SessionTransaction
    source: Path
    source_version: tuple[int, int, int, int, int]
    thumbnails: tuple[tuple[Path, tuple[int, int, int, int, int]], ...]


def _after_commit(session: Session) -> None:
    """SAVEPOINT не гарантирует сохранность внешней транзакции."""
    if session.in_nested_transaction():
        return
    pending = session.info.pop(_QUEUE, [])
    for item in pending:
        try:
            if not item.source.exists() or _version(item.source.stat()) != item.source_version:
                continue
            item.source.unlink(missing_ok=True)
            for path, expected in item.thumbnails:
                if path.exists() and _version(path.stat()) == expected:
                    path.unlink(missing_ok=True)
        except OSError as exc:
            # Данные уже durable; оставшийся временный файл безопаснее ложной ошибки commit.
            logger.warning("Не удалось убрать сохранённый исходник %s: %s", item.source, exc)


def _after_soft_rollback(session: Session, previous: SessionTransaction) -> None:
    """Забыть удаления для откатившейся транзакции и её вложенных операций."""

    def belongs_to_rollback(transaction: SessionTransaction) -> bool:
        current: SessionTransaction | None = transaction
        while current is not None:
            if current is previous:
                return True
            current = current.parent
        return False

    pending = session.info.get(_QUEUE, [])
    session.info[_QUEUE] = [item for item in pending if not belongs_to_rollback(item.transaction)]


def _after_transaction_end(session: Session, transaction: SessionTransaction) -> None:
    """Закрытая без commit сессия не переносит удаления в следующий ход."""
    if transaction.parent is None:
        session.info.pop(_QUEUE, None)


def defer_generated_file_cleanup(
    session: AsyncSession,
    source: Path,
    source_stat: stat_result,
    thumbnails: list[Path],
) -> None:
    """Запомнить прочитанную версию файла; удаление выполняет внешний commit."""
    sync = session.sync_session
    transaction = sync.get_nested_transaction() or sync.get_transaction()
    if transaction is None:
        raise RuntimeError("Удаление исходника требует активной транзакции регистрации")
    if not sync.info.get(_INSTALLED):
        event.listen(sync, "after_commit", _after_commit)
        event.listen(sync, "after_soft_rollback", _after_soft_rollback)
        event.listen(sync, "after_transaction_end", _after_transaction_end)
        sync.info[_INSTALLED] = True
    thumb_versions = []
    for path in thumbnails:
        try:
            thumb_versions.append((path, _version(path.stat())))
        except FileNotFoundError:
            pass
    sync.info.setdefault(_QUEUE, []).append(
        _PendingCleanup(transaction, source, _version(source_stat), tuple(thumb_versions)),
    )
