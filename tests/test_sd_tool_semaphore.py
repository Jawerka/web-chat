"""Shared SD serialization and cancellation for every ToolExecutor caller."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest

from app.integrations import tool_executor
from app.integrations.tool_executor import ToolExecutor
from app.services.turn_exceptions import TurnCancelled


@pytest.mark.asyncio
async def test_sd_slot_reports_queue_and_cancels_before_execution() -> None:
    cancel_event = asyncio.Event()
    progress = AsyncMock()
    executor = ToolExecutor(cancel_event=cancel_event, emit_progress=progress)
    # conftest swaps the module semaphore for each event loop. Resolve it from
    # the module after that fixture has run instead of holding the stale import.
    semaphore = tool_executor._SD_TOOL_SEMAPHORE
    await semaphore.acquire()
    entered = asyncio.Event()

    async def queued_call() -> None:
        async with executor._sd_tool_slot("generate_image"):
            entered.set()

    task = asyncio.create_task(queued_call())
    try:
        for _ in range(20):
            if progress.await_count:
                break
            await asyncio.sleep(0.01)
        assert progress.await_count == 1
        assert progress.await_args.args[0]["detail"] == "В очереди"
        cancel_event.set()
        with pytest.raises(TurnCancelled, match="Генерация отменена"):
            await asyncio.wait_for(task, timeout=0.5)
        assert not entered.is_set()
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        semaphore.release()
