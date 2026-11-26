from __future__ import annotations

import asyncio

import pytest

from app.integrations import mcp_loop, mcp_server
from app.integrations.tool_executor import ToolExecutor, ToolResult


@pytest.mark.asyncio
async def test_mcp_sd_generation_uses_shared_executor(monkeypatch: pytest.MonkeyPatch) -> None:
    mcp_loop.set_main_loop(asyncio.get_running_loop())
    seen: dict[str, object] = {}

    async def fake_run(self: ToolExecutor, name: str, arguments: dict) -> ToolResult:
        seen["name"] = name
        seen["arguments"] = arguments
        return ToolResult(content="mocked", image_urls=[])

    monkeypatch.setattr(ToolExecutor, "run", fake_run)
    tool = await mcp_server.mcp.get_tool("generate_image_tool")
    result = await tool.fn(prompt="test-only")

    assert result == "mocked"
    assert seen["name"] == "generate_image"
    assert seen["arguments"]["prompt"] == "test-only"
    mcp_loop.clear_main_loop()
