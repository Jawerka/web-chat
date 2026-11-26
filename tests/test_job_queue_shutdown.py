"""Остановка очереди ограничена сроком даже при работающем потоке."""

import asyncio
import threading
import time

import pytest

from app.services.job_queue import HeavyJobQueue, JobCancelled, ShutdownInProgress


async def restart_after_thread_finishes(queue):
    deadline = time.monotonic() + 1
    while True:
        try:
            await queue.start()
            return
        except ShutdownInProgress:
            if time.monotonic() > deadline:
                raise
            await asyncio.sleep(0.01)


@pytest.mark.parametrize("queued", [False, True])
@pytest.mark.parametrize("drain", [0, 0.05])
async def test_stop_deadline_includes_running_work(queued, drain):
    queue = HeavyJobQueue(workers=1)
    started, release = threading.Event(), threading.Event()

    def block():
        started.set()
        assert release.wait(2)
        return 1

    running = asyncio.create_task(queue.run_sync(block))
    pending = None
    try:
        assert await asyncio.to_thread(started.wait, 0.5)
        if queued:
            pending = asyncio.create_task(queue.run_sync(lambda: 2))
            await asyncio.sleep(0)
        began = time.monotonic()
        await asyncio.wait_for(queue.stop(drain_timeout=drain), drain + 0.25)
        assert time.monotonic() - began < drain + 0.25
        for task in [running, pending]:
            if task is not None:
                with pytest.raises(JobCancelled):
                    await asyncio.wait_for(task, 0.1)
        with pytest.raises(ShutdownInProgress):
            await queue.run_sync(lambda: 3)
        # Физическая fn ещё выполняется: запуск второго пула запрещён.
        with pytest.raises(ShutdownInProgress):
            await queue.start()
    finally:
        release.set()
        for task in [running, pending]:
            if task is not None and not task.done():
                task.cancel()
        await asyncio.gather(
            *[t for t in [running, pending] if t is not None], return_exceptions=True
        )
        await queue.stop(drain_timeout=0)
    await restart_after_thread_finishes(queue)
    try:
        assert await asyncio.wait_for(queue.run_sync(lambda: 42), 0.5) == 42
    finally:
        await queue.stop(drain_timeout=0)


async def test_drain_delivers_result_before_deadline():
    queue = HeavyJobQueue(workers=1)
    started = threading.Event()

    def quick():
        started.set()
        time.sleep(0.03)
        return 42

    result = asyncio.create_task(queue.run_sync(quick))
    try:
        assert await asyncio.to_thread(started.wait, 0.5)
        await queue.stop(drain_timeout=0.5)
        assert await result == 42
    finally:
        await asyncio.gather(result, return_exceptions=True)
        await queue.stop(drain_timeout=0)


async def test_explicit_restart_recreates_idle_executor():
    queue = HeavyJobQueue(workers=1)
    assert await queue.run_sync(lambda: 1) == 1
    await queue.stop(drain_timeout=0)
    with pytest.raises(ShutdownInProgress):
        await queue.run_sync(lambda: 2)
    await queue.stop(drain_timeout=0)
    await queue.start()
    try:
        assert await queue.run_sync(lambda: 42) == 42
    finally:
        await queue.stop(drain_timeout=0)


async def test_stop_before_start_rejects_lazy_jobs():
    queue = HeavyJobQueue(workers=1)
    await queue.stop(drain_timeout=0)
    try:
        with pytest.raises(ShutdownInProgress):
            await queue.run_sync(lambda: 1)
    finally:
        await queue.stop(drain_timeout=0)
