"""Ошибочный JSON модели возвращается в историю как отказ, ход продолжается."""

import asyncio
import json
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.integrations.llm_client import LLMClient, LLMCompletion, LLMError
from app.integrations.tool_executor import ToolResult
from app.services.agent_orchestrator import AgentOrchestrator
from tests import test_turn_commit_events
from tests.helpers import api_create_conversation

title_finished = test_turn_commit_events.title_finished


@pytest.mark.parametrize("raw", ["null", "[]", '"string"', "3", "true", "{", "", None])
def test_parser_requires_json_object(raw):
    with pytest.raises(LLMError):
        LLMClient.parse_tool_arguments(raw)
    assert LLMClient.parse_tool_arguments("{}") == {}


@pytest.mark.parametrize("raw", ["null", "[]", '"string"', "{", ""])
async def test_bad_call_then_valid_call_recovers_same_turn(
    client,
    test_conv_title,
    monkeypatch,
    title_finished,
    raw,
):
    conv = await api_create_conversation(client, test_conv_title)
    cid = uuid.UUID(conv["id"])
    executed = []

    async def execute(name, executor, args):
        executed.append(name)
        return ToolResult(content="Прочитано", image_urls=[])

    monkeypatch.setattr(
        "app.integrations.tools.handlers.build_tool_registry",
        lambda: SimpleNamespace(execute=execute),
    )
    history = []

    class Model:
        parse_tool_arguments = staticmethod(LLMClient.parse_tool_arguments)
        count = 0

        async def complete(self, messages, **kwargs):
            self.count += 1
            if self.count < 3:
                args = raw if self.count == 1 else json.dumps({"attachment_id": str(uuid.uuid4())})
                return LLMCompletion(
                    content=None,
                    tool_calls=[
                        {
                            "id": "call_" + str(self.count),
                            "type": "function",
                            "function": {"name": "extract_text", "arguments": args},
                        }
                    ],
                )
            history.extend(messages)
            return LLMCompletion(content="Успешно")

        complete_with_stream = complete

    llm = Model()
    result = await AgentOrchestrator(
        llm=llm, sd_webui_url="http://127.0.0.1:9"
    ).run_conversation_turn(cid, "Документ", [], AsyncMock(), asyncio.Event(), wd_tagger=False)
    assert "Успешно" in result.assistant_text
    await asyncio.wait_for(title_finished.wait(), 1)
    assert executed == ["extract_text"]
    results = [m for m in history if m.get("role") == "tool"]
    assert len(results) == 2
    refusal = json.loads(results[0]["content"])
    assert refusal["status"] == "rejected" and refusal["error"] == "invalid_tool_arguments"
    assert results[0]["tool_call_id"] == "call_1" and results[1]["tool_call_id"] == "call_2"
