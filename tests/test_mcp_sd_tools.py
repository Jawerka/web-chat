from __future__ import annotations

import asyncio
import uuid

import pytest

from app.integrations import mcp_loop, mcp_server
from app.integrations.tool_executor import ToolExecutor, ToolResult


@pytest.mark.asyncio
async def test_mcp_sd_generation_uses_shared_executor(monkeypatch: pytest.MonkeyPatch) -> None:
    mcp_loop.set_main_loop(asyncio.get_running_loop())
    seen: dict[str, object] = {}
    owner_id = uuid.UUID("00000000-0000-0000-0000-000000000101")
    conversation_id = uuid.UUID("00000000-0000-0000-0000-000000000102")

    from app.integrations import mcp_auth

    monkeypatch.setattr(mcp_auth, "current_mcp_user_id", lambda: owner_id)

    async def authorize(raw_id: str, raw_owner_id: uuid.UUID) -> uuid.UUID:
        assert raw_id == str(conversation_id)
        assert raw_owner_id == owner_id
        return conversation_id

    monkeypatch.setattr(mcp_auth, "authorize_mcp_conversation", authorize)

    async def fake_run(self: ToolExecutor, name: str, arguments: dict) -> ToolResult:
        seen["name"] = name
        seen["arguments"] = arguments
        seen["conversation_id"] = self._conversation_id
        seen["owner_user_id"] = self._owner_user_id
        return ToolResult(content="mocked", image_urls=[])

    monkeypatch.setattr(ToolExecutor, "run", fake_run)
    # Inspect the registered component directly: public get_tool deliberately
    # hides scope-protected tools when no authenticated MCP request is active.
    tool = await mcp_server.mcp._local_provider.get_tool("generate_image_tool")
    result = await tool.fn(prompt="test-only", conversation_id=str(conversation_id))

    assert result == "mocked"
    assert seen["name"] == "generate_image"
    assert seen["arguments"]["prompt"] == "test-only"
    assert seen["conversation_id"] == conversation_id
    assert seen["owner_user_id"] == owner_id
    mcp_loop.clear_main_loop()
