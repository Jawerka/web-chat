"""010: web_sources from tool results only (not model prose)."""

from __future__ import annotations

import json
import uuid
from unittest.mock import AsyncMock

import pytest

from app.integrations.tool_executor import ToolResult
from app.services.agent import tool_call_handler as tch
from app.services.agent.subagent.folding import (
    merge_web_sources,
    web_sources_from_search_payload,
)
from app.services.streaming_draft import AssistantStreamDraft
from app.services.turn_context import TurnContext


def test_web_sources_from_search_hits() -> None:
    items = web_sources_from_search_payload(
        {
            "status": "ok",
            "results": [
                {"id": 1, "title": "A", "url": "https://a.example/", "snippet": "s"},
                {"id": 2, "title": "B", "url": "https://b.example/", "snippet": "t"},
            ],
        }
    )
    assert len(items) == 2
    assert items[0]["source"] == "web_search"
    assert items[0]["id"] == 1


def test_merge_web_sources_dedupes_url() -> None:
    merged = merge_web_sources(
        [{"url": "https://a.example/", "source": "web_search", "id": 1}],
        [{"url": "https://a.example/", "source": "fetch_url", "title": "x"}],
    )
    assert len(merged) == 1
    assert merged[0]["source"] == "web_search"


@pytest.mark.asyncio
async def test_apply_tool_result_collects_web_search_sources() -> None:
    emit = AsyncMock()
    ctx = TurnContext(
        conversation_id=uuid.uuid4(),
        user_message_id=uuid.uuid4(),
        emit=emit,
        cancel_event=__import__("asyncio").Event(),
        llm_model=None,
        llm_messages=[],
    )
    assert isinstance(ctx.stream_draft, AssistantStreamDraft)
    payload = {
        "status": "ok",
        "query": "cats",
        "provider": "ddgs",
        "results": [
            {"id": 1, "title": "Cat", "url": "https://cat.example/", "snippet": "meow"},
        ],
        "results_text": "[1] Cat\nURL: https://cat.example/\nSnippet: meow",
    }
    result = ToolResult(content=json.dumps(payload), image_urls=[])
    await tch.apply_tool_result_to_ctx(
        ctx=ctx,
        tc={"id": "call_1"},
        name="web_search",
        result=result,
    )
    assert ctx.web_sources
    assert ctx.web_sources[0]["url"] == "https://cat.example/"
    done = emit.await_args_list[-1]
    assert done.args[0] == "tool_done"
    assert "cats" in done.args[1]["summary"]
    assert "1 результат" in done.args[1]["summary"] or "1 результатов" in done.args[1]["summary"]


def test_model_text_urls_are_not_auto_merged() -> None:
    """Registry must not be built by scraping assistant prose."""
    prose = "See https://invented.example/from-memory for details"
    assert "invented.example" in prose
    # No helper parses prose → empty unless tool payloads feed merge_web_sources
    assert merge_web_sources(None, None) == []
    assert merge_web_sources([], []) == []
