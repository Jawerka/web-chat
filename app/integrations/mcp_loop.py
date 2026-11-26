"""Bridge MCP transport-loop calls onto the FastAPI application loop."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

T = TypeVar("T")
_main_loop: asyncio.AbstractEventLoop | None = None
_shutting_down = False


def set_main_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _main_loop, _shutting_down
    _main_loop = loop
    _shutting_down = False


def begin_shutdown() -> None:
    global _shutting_down
    _shutting_down = True


def clear_main_loop() -> None:
    global _main_loop, _shutting_down
    _main_loop = None
    _shutting_down = False


async def run_on_main_loop(coro: Coroutine[Any, Any, T]) -> T:
    """Await a coroutine on app-owned async resources without self-HTTP."""
    loop = _main_loop
    if _shutting_down or loop is None or loop.is_closed():
        coro.close()
        raise RuntimeError("Application async lifecycle is shutting down")
    if asyncio.get_running_loop() is loop:
        return await coro
    if not loop.is_running():
        coro.close()
        raise RuntimeError("Application event loop is not running")
    try:
        future = asyncio.run_coroutine_threadsafe(coro, loop)
    except RuntimeError:
        coro.close()
        raise
    try:
        return await asyncio.wrap_future(future)
    except asyncio.CancelledError:
        future.cancel()
        raise
