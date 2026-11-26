"""Реальный серверный запрет инструментов до SD semaphore/обработчика."""

import asyncio
import json
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.integrations.llm_client import LLMClient, LLMCompletion
from app.integrations.tool_definitions import TOOL_DEFINITIONS
from app.integrations.tool_executor import ToolResult
from app.services.agent import orchestrator as orchestrator_module
from app.services.agent import tool_call_handler
from app.services.agent_orchestrator import AgentOrchestrator
from tests import test_turn_commit_events
from tests.helpers import api_create_conversation

title_finished = test_turn_commit_events.title_finished


def call(name, args):
    return {
        "id": "call_" + name,
        "type": "function",
        "function": {
            "name": name,
            "arguments": json.dumps(args),
        },
    }


async def test_forbidden_sd_does_not_wait_for_sd_and_next_tool_runs(
    client,
    test_conv_title,
    monkeypatch,
    title_finished,
):
    conv = await api_create_conversation(client, test_conv_title)
    cid = uuid.UUID(conv["id"])
    executed = []

    async def execute(name, executor, args):
        executed.append(name)
        return ToolResult(content="Документ прочитан", image_urls=[])

    monkeypatch.setattr(
        "app.integrations.tools.handlers.build_tool_registry",
        lambda: SimpleNamespace(execute=execute),
    )
    monkeypatch.setattr(tool_call_handler, "_SD_TOOL_SEMAPHORE", asyncio.Semaphore(0))
    allowed_defs = [t for t in TOOL_DEFINITIONS if t["function"]["name"] == "extract_text"]
    monkeypatch.setattr(orchestrator_module, "tools_for_preset_slug", lambda *a, **kw: allowed_defs)
    messages_seen = []

    class Model:
        parse_tool_arguments = staticmethod(LLMClient.parse_tool_arguments)
        count = 0

        async def complete(self, messages, **kwargs):
            self.count += 1
            if self.count == 1:
                return LLMCompletion(
                    content=None,
                    tool_calls=[
                        call("generate_image", {"prompt": "forbidden"}),
                        call("extract_text", {"attachment_id": str(uuid.uuid4())}),
                    ],
                )
            messages_seen.extend(messages)
            return LLMCompletion(content="Готово")

        complete_with_stream = complete

    llm = Model()
    await asyncio.wait_for(
        AgentOrchestrator(llm=llm, sd_webui_url="http://127.0.0.1:9").run_conversation_turn(
            cid, "Документ", [], AsyncMock(), asyncio.Event(), wd_tagger=False
        ),
        1,
    )
    await asyncio.wait_for(title_finished.wait(), 1)
    assert executed == ["extract_text"]
    results = [m["content"] for m in messages_seen if m.get("role") == "tool"]
    assert any('"tool_not_allowed"' in text for text in results)
