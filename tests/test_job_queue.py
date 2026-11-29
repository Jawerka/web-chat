"""P1.2: очередь тяжёлых операций."""

from __future__ import annotations

import asyncio
import threading
import time

import pytest

from app.services.job_queue import HeavyJobQueue, JobCancelled, QueueCapacityExceeded


@pytest.mark.asyncio
async def test_heavy_job_queue_runs_sync_function() -> None:
    queue = HeavyJobQueue(workers=1)
    await queue.start()
    try:
        result = await queue.run_sync(lambda x: x + 1, 41, operation="add")
        assert result == 42
    finally:
        await queue.stop()


@pytest.mark.asyncio
async def test_heavy_job_queue_respects_cancel_before_start() -> None:
    queue = HeavyJobQueue(workers=1)
    await queue.start()
    cancel = asyncio.Event()
    cancel.set()
    try:
        with pytest.raises(JobCancelled):
            await queue.run_sync(
                time.sleep,
                5,
                cancel_event=cancel,
                operation="sleep",
            )
    finally:
        await queue.stop()


@pytest.mark.asyncio
async def test_heavy_job_queue_serializes_with_one_worker() -> None:
    queue = HeavyJobQueue(workers=1)
    await queue.start()
    order: list[int] = []

    def work(n: int) -> int:
        order.append(n)
        time.sleep(0.05)
        return n

    try:
        results = await asyncio.gather(
            queue.run_sync(work, 1, operation="a"),
            queue.run_sync(work, 2, operation="b"),
        )
        assert results == [1, 2]
        assert order == [1, 2]
    finally:
        await queue.stop()


@pytest.mark.asyncio
async def test_heavy_job_queue_rejects_when_pending_capacity_is_full() -> None:
    queue = HeavyJobQueue(workers=1, max_pending=1)
    await queue.start()
    started = threading.Event()
    release = threading.Event()

    def work() -> str:
        started.set()
        release.wait(timeout=3)
        return "done"

    active = asyncio.create_task(queue.run_sync(work, operation="active"))
    queued = None
    try:
        assert await asyncio.to_thread(started.wait, 2)
        queued = asyncio.create_task(queue.run_sync(lambda: "queued", operation="queued"))
        for _ in range(50):
            if queue.pending_count == 1:
                break
            await asyncio.sleep(0.01)
        assert queue.pending_count == 1
        with pytest.raises(QueueCapacityExceeded, match="Очередь занята"):
            await queue.run_sync(lambda: "overflow", operation="overflow")
    finally:
        release.set()
        await asyncio.gather(active, *(tuple([queued]) if queued else ()), return_exceptions=True)
        await queue.stop()
