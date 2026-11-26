"""Очередь остаётся работоспособной после отмены ожидающего клиента."""

import asyncio
import threading

import pytest

from app.services.job_queue import HeavyJobQueue


async def abandon(task, method):
    if method == "cancel":
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    else:
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(task, 0.02)


@pytest.mark.parametrize("method", ["cancel", "timeout"])
@pytest.mark.parametrize("stage", ["waiting", "running"])
async def test_next_job_survives_abandoned_cancelled_job(method, stage):
    queue = HeavyJobQueue(workers=1)
    started, release = threading.Event(), threading.Event()
    cancel = asyncio.Event()

    def block():
        started.set()
        assert release.wait(2), "test did not release worker"
        return 1

    first = asyncio.create_task(
        queue.run_sync(block, cancel_event=cancel if stage == "running" else None)
    )
    try:
        assert await asyncio.to_thread(started.wait, 0.5)
        if stage == "waiting":
            abandoned = asyncio.create_task(queue.run_sync(lambda: 2, cancel_event=cancel))
            await asyncio.sleep(0)
        else:
            abandoned = first
        await abandon(abandoned, method)
        cancel.set()
        release.set()
        if stage == "waiting":
            assert await first == 1
        assert await asyncio.wait_for(queue.run_sync(lambda: 42), 0.5) == 42
    finally:
        release.set()
        if not first.done():
            await asyncio.gather(first, return_exceptions=True)
        await queue.stop(drain_timeout=0)


async def test_cancelled_pending_job_has_no_side_effect_without_cancel_event():
    queue = HeavyJobQueue(workers=1)
    started, release = threading.Event(), threading.Event()
    effects = []

    def block():
        started.set()
        assert release.wait(2)

    first = asyncio.create_task(queue.run_sync(block))
    try:
        assert await asyncio.to_thread(started.wait, 0.5)
        pending = asyncio.create_task(queue.run_sync(lambda: effects.append("should not run")))
        await asyncio.sleep(0)
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
        release.set()
        await first
        assert await asyncio.wait_for(queue.run_sync(lambda: 42), 0.5) == 42
        assert effects == []
    finally:
        release.set()
        await queue.stop(drain_timeout=0)


async def test_abandoned_job_exception_does_not_kill_worker():
    queue = HeavyJobQueue(workers=1)
    started, release = threading.Event(), threading.Event()

    def fail():
        started.set()
        assert release.wait(2)
        raise ValueError("synthetic failure")

    task = asyncio.create_task(queue.run_sync(fail))
    try:
        assert await asyncio.to_thread(started.wait, 0.5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        release.set()
        assert await asyncio.wait_for(queue.run_sync(lambda: 42), 0.5) == 42
    finally:
        release.set()
        await queue.stop(drain_timeout=0)
