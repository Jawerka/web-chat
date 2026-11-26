"""Очередь публикует живые/занятые обработчики и реальный возраст ожидания."""

import asyncio
import threading
from unittest.mock import AsyncMock

import pytest

from app.services import health_service as health
from app.services.job_queue import HeavyJobQueue, JobCancelled


async def test_queue_idle_snapshot():
    queue = HeavyJobQueue(workers=2)
    await queue.start()
    try:
        info = queue.health_snapshot()
        assert info["state"] == "running"
        assert info["configured_workers"] == info["live_workers"] == 2
        assert info["busy_workers"] == info["pending"] == 0
        assert info["oldest_wait_sec"] == info["oldest_running_sec"] == 0
    finally:
        await queue.stop(drain_timeout=0)


async def test_queue_busy_and_aged_pending_snapshot():
    queue = HeavyJobQueue(workers=1)
    entered, release = threading.Event(), threading.Event()

    def block():
        entered.set()
        assert release.wait(2)
        return 1

    first = asyncio.create_task(queue.run_sync(block))
    pending = None
    try:
        assert await asyncio.to_thread(entered.wait, 0.5)
        pending = asyncio.create_task(queue.run_sync(lambda: 2))
        await asyncio.sleep(0.02)
        info = queue.health_snapshot()
        assert info["live_workers"] == info["busy_workers"] == 1
        assert info["pending"] == 1
        assert info["oldest_wait_sec"] >= 0.01
        assert info["oldest_running_sec"] >= info["oldest_wait_sec"]
        release.set()
        assert await first == 1
        assert await pending == 2
        info = queue.health_snapshot()
        assert info["busy_workers"] == info["pending"] == 0
    finally:
        release.set()
        await asyncio.gather(
            *[t for t in [first, pending] if t is not None], return_exceptions=True
        )
        await queue.stop(drain_timeout=0)


def mock_other_probes(monkeypatch):
    for method, id in [
        ("_probe_llm", "llm"),
        ("_probe_sd", "sd"),
        ("_probe_database", "database"),
        ("_probe_wd_tagger", "wd_tagger"),
    ]:
        monkeypatch.setattr(
            health, method, AsyncMock(return_value=health.ServiceProbe(id=id, name=id, status="ok"))
        )
    monkeypatch.setattr(
        health, "_probe_mcp", lambda: health.ServiceProbe(id="mcp", name="mcp", status="ok")
    )


async def test_lost_worker_warns_in_health(monkeypatch):
    queue = HeavyJobQueue(workers=1)
    await queue.start()
    monkeypatch.setattr(health, "heavy_job_queue", queue)
    mock_other_probes(monkeypatch)
    try:
        queue._worker_tasks[0].cancel()
        await asyncio.gather(*queue._worker_tasks, return_exceptions=True)
        report = await health.build_health_report()
        assert report.job_queue["live_workers"] == 0
        assert report.status == "degraded"
        app = next(p for p in report.services if p.id == "app")
        assert app.status == "degraded"
        assert "очеред" in app.detail.lower()
    finally:
        await queue.stop(drain_timeout=0)


async def test_health_api_exposes_queue_snapshot(client, monkeypatch):
    queue = HeavyJobQueue(workers=2)
    await queue.start()
    monkeypatch.setattr(health, "heavy_job_queue", queue)
    mock_other_probes(monkeypatch)
    try:
        response = await client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["job_queue"]["configured_workers"] == 2
        assert data["job_queue"]["live_workers"] == 2
        assert data["job_queue_pending"] == data["job_queue"]["pending"] == 0
        assert data["status"] == "ok"
    finally:
        await queue.stop(drain_timeout=0)


async def test_stopped_queue_reports_unfinished_physical_work():
    queue = HeavyJobQueue(workers=1)
    entered, release = threading.Event(), threading.Event()

    def block():
        entered.set()
        assert release.wait(2)

    task = asyncio.create_task(queue.run_sync(block))
    try:
        assert await asyncio.to_thread(entered.wait, 0.5)
        await queue.stop(drain_timeout=0)
        with pytest.raises(JobCancelled):
            await task
        info = queue.health_snapshot()
        assert info["state"] == "stopped"
        assert info["live_workers"] == info["busy_workers"] == info["pending"] == 0
        assert info["unfinished_threads"] == info["detached_threads"] == 1
    finally:
        release.set()
        await asyncio.gather(task, return_exceptions=True)
        await queue.stop(drain_timeout=0)


async def test_cancelled_pending_job_is_not_reported_as_waiting():
    queue = HeavyJobQueue(workers=1)
    entered, release = threading.Event(), threading.Event()

    def block():
        entered.set()
        assert release.wait(2)

    first = asyncio.create_task(queue.run_sync(block))
    pending = None
    try:
        assert await asyncio.to_thread(entered.wait, 0.5)
        pending = asyncio.create_task(queue.run_sync(lambda: 2))
        await asyncio.sleep(0)
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
        assert queue.health_snapshot()["pending"] == 0
        assert queue.pending_count == 0
    finally:
        release.set()
        await asyncio.gather(
            *[t for t in [first, pending] if t is not None], return_exceptions=True
        )
        await queue.stop(drain_timeout=0)
