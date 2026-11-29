"""Интеграционный тест: лимит img2img в одном ходе."""

from __future__ import annotations

import asyncio
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.integrations.llm_client import LLMCompletion
from app.services.agent_orchestrator import AgentOrchestrator
from tests.helpers import api_create_conversation


@pytest.mark.asyncio
async def test_image_budget_limits_img2img_calls_in_one_turn(
    client,
    test_conv_title: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Три разрешенных кадра исчерпывают бюджет; следующий img2img не выполняется."""
    from app.config import settings

    monkeypatch.setattr(settings, "max_generated_images_per_turn", 3)
    monkeypatch.setattr(settings, "sd_txt2img_max_n_iter", 3)

    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])

    tool_call = {
        "id": "call_1",
        "type": "function",
        "function": {
            "name": "img2img",
            "arguments": '{"prompt": "loop"}',
        },
    }
    completion = LLMCompletion(
        content=None,
        tool_calls=[tool_call],
        finish_reason="tool_calls",
    )

    round_no = 0

    def _next_args(_raw: str) -> dict:
        nonlocal round_no
        round_no += 1
        return {"prompt": f"loop-{round_no}"}

    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(side_effect=_next_args)
    mock_llm.complete_with_stream = AsyncMock(return_value=completion)

    mock_tools = MagicMock()
    mock_tools.run = AsyncMock(
        return_value=MagicMock(content="ok", image_urls=[], image_asset_ids=[]),
    )

    orchestrator = AgentOrchestrator(llm=mock_llm, tool_executor=mock_tools)
    emit = AsyncMock()

    result = await orchestrator.run_conversation_turn(
        conv_id,
        "нарисуй",
        [],
        emit,
        asyncio.Event(),
    )

    assert mock_tools.run.await_count == 3
    assert result.image_urls == []
    assert any(c.args[0] == "done" for c in emit.call_args_list)


@pytest.mark.asyncio
async def test_single_generate_image_count_ten_reaches_executor(
    client,
    test_conv_title: str,
) -> None:
    """Один вызов count=10 сохраняет count при передаче исполнителю."""
    import json

    from app.integrations.tool_executor import ToolResult

    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    tool_call = {
        "id": "count_ten",
        "type": "function",
        "function": {
            "name": "generate_image",
            "arguments": json.dumps({"prompt": "ten variants", "count": 10}),
        },
    }
    tool_completion = LLMCompletion(
        content=None,
        tool_calls=[tool_call],
        finish_reason="tool_calls",
    )
    final_completion = LLMCompletion(
        content="Готово.",
        tool_calls=[],
        finish_reason="stop",
    )
    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(side_effect=json.loads)
    mock_llm.complete_with_stream = AsyncMock(
        side_effect=[tool_completion, final_completion],
    )

    image_ids = [str(uuid.uuid4()) for _ in range(3)]

    async def run_tool(_name: str, args: dict) -> ToolResult:
        assert args["count"] == 10
        return ToolResult(
            content="Готово 3 из 10, остальные не удалось создать.",
            image_urls=[f"/media/asset/{asset_id}" for asset_id in image_ids],
            image_asset_ids=image_ids,
        )

    mock_tools = MagicMock()
    mock_tools.run = AsyncMock(side_effect=run_tool)
    orchestrator = AgentOrchestrator(llm=mock_llm, tool_executor=mock_tools)
    emit = AsyncMock()

    result = await orchestrator.run_conversation_turn(
        conv_id,
        "сделай 10 изображений",
        [],
        emit,
        asyncio.Event(),
    )

    assert mock_tools.run.await_count == 1
    assert len(result.image_urls) == 3
    assert "Готово 3 из 10, остальные не удалось создать." in result.assistant_text


@pytest.mark.asyncio
async def test_ten_generate_image_calls_run_and_eleventh_is_reported(
    client,
    test_conv_title: str,
) -> None:
    """Десять уникальных generate_image вызовов расходуют бюджет; 11-й не запускается."""
    import json

    from app.integrations.tool_executor import ToolResult

    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    tool_calls = [
        {
            "id": f"call_{index}",
            "type": "function",
            "function": {
                "name": "generate_image",
                "arguments": json.dumps({"prompt": f"scene {index}", "count": 1}),
            },
        }
        for index in range(11)
    ]
    completion = LLMCompletion(content=None, tool_calls=tool_calls, finish_reason="tool_calls")
    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(side_effect=json.loads)
    mock_llm.complete_with_stream = AsyncMock(return_value=completion)

    calls = 0

    async def run_tool(_name: str, _args: dict) -> ToolResult:
        nonlocal calls
        calls += 1
        asset_id = str(uuid.uuid4())
        return ToolResult(
            content="ok",
            image_urls=[f"/media/asset/{asset_id}"],
            image_asset_ids=[asset_id],
        )

    mock_tools = MagicMock()
    mock_tools.run = AsyncMock(side_effect=run_tool)
    orchestrator = AgentOrchestrator(llm=mock_llm, tool_executor=mock_tools)
    emit = AsyncMock()

    result = await orchestrator.run_conversation_turn(
        conv_id,
        "сделай 11 изображений",
        [],
        emit,
        asyncio.Event(),
    )

    assert calls == 10
    assert len(result.image_urls) == 10
    assert "Готово 10 из 11" in result.assistant_text
    assert "лимит 10 изображений за ход" in result.assistant_text
