from __future__ import annotations

import asyncio
import threading

import pytest

from app.integrations import mcp_loop


@pytest.fixture(autouse=True)
def _reset_loop_registry() -> None:
    mcp_loop.clear_main_loop()
    yield
    mcp_loop.clear_main_loop()


@pytest.mark.asyncio
async def test_foreign_transport_loop_dispatches_to_app_loop() -> None:
    app_loop = asyncio.new_event_loop()
    app_thread = threading.Thread(target=app_loop.run_forever, daemon=True)
    app_thread.start()
    mcp_loop.set_main_loop(app_loop)

    async def current_thread_id() -> int:
        return threading.get_ident()

    try:
        app_thread_id = await mcp_loop.run_on_main_loop(current_thread_id())
        assert app_thread_id == app_thread.ident
    finally:
        mcp_loop.clear_main_loop()
        app_loop.call_soon_threadsafe(app_loop.stop)
        app_thread.join(timeout=2)
        app_loop.close()


@pytest.mark.asyncio
async def test_same_loop_dispatch_awaits_directly() -> None:
    loop = asyncio.get_running_loop()
    mcp_loop.set_main_loop(loop)
    assert await mcp_loop.run_on_main_loop(asyncio.sleep(0, result="ok")) == "ok"


@pytest.mark.asyncio
async def test_shutdown_rejects_new_dispatch_and_closes_coroutine() -> None:
    mcp_loop.set_main_loop(asyncio.get_running_loop())
    pending = asyncio.sleep(0)
    mcp_loop.begin_shutdown()
    with pytest.raises(RuntimeError, match="shutting down"):
        await mcp_loop.run_on_main_loop(pending)
    assert pending.cr_frame is None


@pytest.mark.asyncio
async def test_cancelling_transport_dispatch_cancels_app_task() -> None:
    app_loop = asyncio.new_event_loop()
    app_thread = threading.Thread(target=app_loop.run_forever, daemon=True)
    app_thread.start()
    mcp_loop.set_main_loop(app_loop)
    started = threading.Event()
    cancelled = threading.Event()

    async def blocked() -> None:
        try:
            started.set()
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    try:
        task = asyncio.create_task(mcp_loop.run_on_main_loop(blocked()))
        assert await asyncio.to_thread(started.wait, 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert await asyncio.to_thread(cancelled.wait, 2)
    finally:
        mcp_loop.clear_main_loop()
        app_loop.call_soon_threadsafe(app_loop.stop)
        app_thread.join(timeout=2)
        app_loop.close()
