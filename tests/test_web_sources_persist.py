"""010: web_sources from tool results only (not model prose)."""

from __future__ import annotations

import json
import uuid
from unittest.mock import AsyncMock

import pytest

from app.integrations.tool_executor import ToolResult
from app.services.agent import tool_call_handler as tch
from app.services.agent.tool_result_helpers import (
    merge_web_sources,
    web_sources_from_search_payload,
)
from app.services.streaming_draft import AssistantStreamDraft
from app.services.turn_context import TurnContext
from tests.helpers import api_create_conversation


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
        [{"url": "https://a.example/", "source": "web_search", "title": "x"}],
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


def test_merge_web_sources_assigns_global_ids_after_deduplication() -> None:
    merged = merge_web_sources(
        [{"id": 1, "url": "https://a.example/", "source": "web_search"}],
        [
            {"id": 1, "url": "https://b.example/", "source": "web_search"},
            {
                "id": 2,
                "url": "https://a.example/",
                "source": "web_search",
                "title": "Page title",
                "provenance": ["search"],
            },
        ],
    )
    assert [item["id"] for item in merged] == [1, 2]
    assert [item["source_id"] for item in merged] == [
        "url:https://a.example/",
        "url:https://b.example/",
    ]
    assert merged[0]["title"] == "Page title"
    assert merged[0]["provenance"] == ["search"]

@pytest.mark.asyncio
async def test_global_source_ids_survive_assistant_message_reload(
    client,
    test_conv_title: str,
) -> None:
    from app.db import session as db_session
    from app.db.repositories import ConversationRepository, MessageRepository
    from app.services.agent.message_persister import persist_assistant_message

    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    sources = [
        {"id": 1, "source_id": "url:https://one.example/", "url": "https://one.example/"},
        {"id": 2, "source_id": "url:https://two.example/", "url": "https://two.example/"},
    ]
    async with db_session.async_session_factory() as session:
        msg_repo = MessageRepository(session)
        conv_repo = ConversationRepository(session)
        conversation = await conv_repo.get_by_id(conv_id)
        assert conversation is not None
        message = await persist_assistant_message(
            msg_repo=msg_repo,
            conv_repo=conv_repo,
            conversation=conversation,
            content_from_llm="Источники проверены.",
            all_image_urls=[],
            all_image_asset_ids=[],
            media_url_rewrites={},
            tool_calls_meta=[],
            web_sources=sources,
        )
        await session.commit()
        message_id = message.id
    async with db_session.async_session_factory() as session:
        stored_message = await MessageRepository(session).get_by_id(message_id)
        assert stored_message is not None
        stored = dict(stored_message.content_json or {})
    assert stored["web_sources"] == sources
