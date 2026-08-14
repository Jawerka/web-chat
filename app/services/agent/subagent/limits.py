"""Лимиты дерева субагентов: глубина, слоты, таймаут."""

from __future__ import annotations

import asyncio

from app.config import settings

SLOT_ACQUIRED = "acquired"
SLOT_TIMEOUT = "timeout"
SLOT_CANCELLED = "cancelled"

_SLOT_WAIT_CAP_SEC = 30.0


def depth_exceeded(current_depth: int) -> bool:
    """True, если spawn из current_depth дал бы depth > MAX_SUBAGENT_DEPTH."""
    return int(current_depth) >= int(settings.max_subagent_depth)


def can_spawn(current_depth: int) -> bool:
    """True, если агент на current_depth может вызвать spawn_subagent."""
    return not depth_exceeded(current_depth)


def child_depth(parent_depth: int) -> int:
    """Глубина потомка (координатор = 0)."""
    return int(parent_depth) + 1


def make_subagent_slot(limit: int | None = None) -> asyncio.Semaphore:
    """Семафор живых субагентов на одно дерево хода."""
    n = int(settings.max_concurrent_subagents if limit is None else limit)
    if n < 1:
        n = 1
    return asyncio.Semaphore(n)


def run_timeout_sec() -> float:
    """Таймаут одного run (сек); 0 в конфиге = MCP_TIMEOUT."""
    return float(settings.effective_subagent_timeout_sec)


def slot_wait_timeout_sec() -> float:
    """Сколько ждать свободный слот до reject (не полный run timeout)."""
    return min(_SLOT_WAIT_CAP_SEC, run_timeout_sec())


async def acquire_subagent_slot(
    slot: asyncio.Semaphore,
    *,
    timeout: float,
    cancel_event: asyncio.Event | None = None,
) -> str:
    """
    Занять слот дерева.

    Returns:
        SLOT_ACQUIRED | SLOT_TIMEOUT | SLOT_CANCELLED
    """
    if cancel_event is not None and cancel_event.is_set():
        return SLOT_CANCELLED

    wait_sec = float(timeout)
    if wait_sec <= 0:
        if slot.locked():
            return SLOT_TIMEOUT
        await slot.acquire()
        if cancel_event is not None and cancel_event.is_set():
            slot.release()
            return SLOT_CANCELLED
        return SLOT_ACQUIRED

    acquire_task = asyncio.create_task(slot.acquire())
    timeout_task = asyncio.create_task(asyncio.sleep(wait_sec))
    cancel_task: asyncio.Task[bool] | None = None
    if cancel_event is not None:
        cancel_task = asyncio.create_task(cancel_event.wait())

    wait_set: set[asyncio.Task[object]] = {acquire_task, timeout_task}
    if cancel_task is not None:
        wait_set.add(cancel_task)

    def _release_if_acquired() -> None:
        acquired_ok = (
            acquire_task.done()
            and not acquire_task.cancelled()
            and acquire_task.exception() is None
        )
        if acquired_ok:
            slot.release()

    try:
        done, _pending = await asyncio.wait(
            wait_set,
            return_when=asyncio.FIRST_COMPLETED,
        )
        acquired = (
            acquire_task in done
            and not acquire_task.cancelled()
            and acquire_task.exception() is None
        )
        if acquired:
            if cancel_event is not None and cancel_event.is_set():
                slot.release()
                return SLOT_CANCELLED
            return SLOT_ACQUIRED
        acquired_ok = (
            acquire_task.done()
            and not acquire_task.cancelled()
            and acquire_task.exception() is None
        )
        if acquired_ok:
            slot.release()
        else:
            acquire_task.cancel()
            try:
                await acquire_task
            except asyncio.CancelledError:
                pass
            else:
                _release_if_acquired()
        if cancel_event is not None and cancel_event.is_set():
            return SLOT_CANCELLED
        return SLOT_TIMEOUT
    finally:
        if not timeout_task.done():
            timeout_task.cancel()
        if cancel_task is not None and not cancel_task.done():
            cancel_task.cancel()
