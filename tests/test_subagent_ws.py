"""T043: WS subagent_start/progress/done, connected.subagents, F5 snapshot."""

from __future__ import annotations

import asyncio
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.api.ws_events import emit_progress
from app.api.ws_manager import manager
from app.db import session as db_session
from app.db.models import MessageRole, SubagentRunStatus
from app.db.repositories import MessageRepository, SubagentRunRepository
from app.db.session import dispose_database, init_db
from app.integrations.llm_client import LLMCompletion
from app.main import create_app
from app.services.agent.subagent.runner import SubagentRunner
from app.services.agent.subagent.status import title_for_role
from app.services.conversation_tool_state import ConversationToolState
from app.services.generation_state import get_generation_state
from app.services.streaming_draft import AssistantStreamDraft
from tests.helpers import api_create_conversation, sync_api_create_conversation
from tests.safety import safe_configure_database


def _mock_plain_llm(text: str = "Worker done.") -> MagicMock:
    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={})
    mock_llm.complete = AsyncMock(
        return_value=LLMCompletion(
            content=text,
            tool_calls=[],
            finish_reason="stop",
        )
    )
    mock_llm.resolve_model = AsyncMock(return_value="test-model")
    return mock_llm


def _mock_tool_then_stop_llm() -> MagicMock:
    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={"prompt": "sunset"})
    mock_llm.complete = AsyncMock(
        side_effect=[
            LLMCompletion(
                content=None,
                tool_calls=[
                    {
                        "id": "call_img",
                        "type": "function",
                        "function": {
                            "name": "generate_image",
                            "arguments": '{"prompt": "sunset"}',
                        },
                    }
                ],
                finish_reason="tool_calls",
            ),
            LLMCompletion(
                content="Generated one image.",
                tool_calls=[],
                finish_reason="stop",
            ),
        ]
    )
    mock_llm.resolve_model = AsyncMock(return_value="test-model")
    return mock_llm


def _event_types(emitted: list[tuple[str, dict]]) -> list[str]:
    return [name for name, _payload in emitted]


@pytest.fixture
def sync_client(tmp_path, monkeypatch):
    """Синхронный TestClient для кадра connected."""
    db_file = tmp_path / "subagent-ws.sqlite"
    db_url = f"sqlite+aiosqlite:///{db_file}"

    async def _init() -> None:
        await dispose_database()
        safe_configure_database(db_url)
        await init_db()

    asyncio.run(_init())
    noop = type("T", (), {})()
    stop = type("E", (), {"set": lambda self: None})()
    monkeypatch.setattr("app.integrations.mcp_server.start_mcp_background", lambda: noop)
    monkeypatch.setattr("app.main.start_mcp_background", lambda: noop)
    monkeypatch.setattr(
        "app.main.start_retention_background",
        lambda: (noop, stop),
    )
    app = create_app()
    with TestClient(app) as client:
        yield client


@pytest.mark.asyncio
async def test_runner_emits_start_progress_done(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Please delegate",
        )
        await session.commit()
        user_id = user_msg.id

    emitted: list[tuple[str, dict]] = []

    async def emit(event_type: str, payload: dict) -> None:
        emitted.append((event_type, payload))

    fold = await SubagentRunner(llm=_mock_plain_llm()).run(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        parent_depth=0,
        role="general",
        task="Do the isolated task",
        emit=emit,
        tool_state=ConversationToolState(),
    )
    assert fold["status"] == "succeeded"
    types = _event_types(emitted)
    assert types[0] == "subagent_start"
    assert "subagent_progress" in types
    assert types[-1] == "subagent_done"
    start = emitted[0][1]
    assert start["parent_id"] is None
    assert start["role"] == "general"
    assert start["depth"] == 1
    assert start["title"] == title_for_role("general")
    assert start["id"] == fold["run_id"]
    stages = [p["stage"] for t, p in emitted if t == "subagent_progress"]
    assert "llm" in stages
    assert "fold" in stages
    done = emitted[-1][1]
    assert done["id"] == fold["run_id"]
    assert done["status"] == "succeeded"
    assert "Worker done" in done["summary"]


@pytest.mark.asyncio
async def test_runner_emits_tool_stage(
    client,
    test_conv_title: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.integrations.tool_executor import ToolExecutor, ToolResult

    conv = await api_create_conversation(
        client,
        test_conv_title,
        preset_slug="image_gen",
    )
    conv_id = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Нарисуй закат",
        )
        await session.commit()
        user_id = user_msg.id

    asset_id = "11111111-1111-1111-1111-111111111111"
    url = f"/media/asset/{asset_id}"

    async def _fake_run(self, name: str, arguments: dict) -> ToolResult:
        return ToolResult(
            content=f"URL: {url}",
            image_urls=[url],
            image_asset_ids=[asset_id],
        )

    monkeypatch.setattr(ToolExecutor, "run", _fake_run)
    emitted: list[tuple[str, dict]] = []

    async def emit(event_type: str, payload: dict) -> None:
        emitted.append((event_type, payload))

    fold = await SubagentRunner(llm=_mock_tool_then_stop_llm()).run(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        parent_depth=0,
        role="image",
        task="Generate sunset",
        emit=emit,
        tool_state=ConversationToolState(),
    )
    assert fold["status"] == "succeeded"
    tool_events = [p for t, p in emitted if t == "subagent_progress" and p.get("stage") == "tool"]
    assert tool_events
    assert tool_events[0]["detail"] == "generate_image"
    start = next(p for t, p in emitted if t == "subagent_start")
    assert start["title"] == "Генерация изображения"
    assert start["role"] == "image"


@pytest.mark.asyncio
async def test_generation_state_includes_live_subagents(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    run_id: uuid.UUID
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Go",
        )
        await session.commit()
        run = await SubagentRunRepository(session).create(
            conversation_id=conv_id,
            source_user_message_id=user_msg.id,
            depth=1,
            role="document",
            task="Parse the attachment",
            status=SubagentRunStatus.RUNNING.value,
        )
        await session.commit()
        run_id = run.id

    manager.clear_streaming_message(conv_id)
    with patch.object(manager, "is_busy", return_value=True):
        async with db_session.async_session_factory() as session:
            state = await get_generation_state(session, conv_id)

    assert state["in_progress"] is True
    assert state["subagents"]
    item = state["subagents"][0]
    assert item["id"] == str(run_id)
    assert item["role"] == "document"
    assert item["status"] == "running"
    assert item["title"] == "Разбор документа"
    assert item["depth"] == 1

    with patch.object(manager, "is_busy", return_value=True):
        rest = await client.get(f"/api/conversations/{conv_id}/generation-status")
        body = rest.json()
    assert rest.status_code == 200
    assert body["in_progress"] is True
    assert body["subagents"][0]["id"] == str(run_id)


@pytest.mark.asyncio
async def test_generation_state_subagents_empty_when_idle(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        state = await get_generation_state(session, conv_id)
    assert state["in_progress"] is False
    assert state["subagents"] == []


@pytest.mark.asyncio
async def test_emit_progress_attaches_subagents(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Go",
        )
        await session.commit()
        await SubagentRunRepository(session).create(
            conversation_id=conv_id,
            source_user_message_id=user_msg.id,
            depth=1,
            role="image",
            task="Draw",
            status=SubagentRunStatus.RUNNING.value,
        )
        await session.commit()

    await emit_progress(conv_id, {"stage": "llm_tools", "label": "Субагент: генерация"})
    cached = manager.get_progress(conv_id)
    assert cached is not None
    assert cached["subagents"]
    assert cached["subagents"][0]["role"] == "image"
    assert cached["subagents"][0]["title"] == "Генерация изображения"


@pytest.mark.asyncio
async def test_draft_stores_active_subagents(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    emitted: list[tuple[str, dict]] = []

    async def emit(event_type: str, payload: dict) -> None:
        emitted.append((event_type, payload))

    draft = AssistantStreamDraft(conv_id, emit)
    run_id = str(uuid.uuid4())
    await draft.apply_subagent_event(
        "subagent_start",
        {
            "id": run_id,
            "parent_id": None,
            "role": "document",
            "depth": 1,
            "title": "Разбор документа",
        },
    )
    await draft.apply_subagent_event(
        "subagent_progress",
        {"id": run_id, "stage": "tool", "detail": "extract_text"},
    )
    cj = draft._content_json()
    assert cj["active_subagents"]
    item = cj["active_subagents"][0]
    assert item["id"] == run_id
    assert item["role"] == "document"
    assert item["status"] == "running"
    assert item["stage"] == "tool"
    assert "run_id" not in item
    await draft.apply_subagent_event(
        "subagent_done",
        {"id": run_id, "status": "succeeded", "summary": "ok"},
    )
    after = draft._content_json()
    active = after.get("active_subagents") or []
    assert active == []
    assert all(str(x.get("id")) != run_id for x in active)
    hist = after.get("subagents") or []
    done_item = next((x for x in hist if str(x.get("id")) == run_id), None)
    assert done_item is not None
    assert done_item["status"] == "succeeded"
    assert done_item.get("summary") == "ok"
    assert "run_id" not in done_item
    assert draft.message_id is not None
    async with db_session.async_session_factory() as session:
        msg = await MessageRepository(session).get_by_id(draft.message_id)
        assert msg is not None
        stored = msg.content_json or {}
        assert stored.get("active_subagents") == []
        stored_hist = stored.get("subagents") or []
        assert any(str(x.get("id")) == run_id for x in stored_hist)


@pytest.mark.asyncio
async def test_draft_done_drops_only_that_id_from_active_subagents(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    emitted: list[tuple[str, dict]] = []

    async def emit(event_type: str, payload: dict) -> None:
        emitted.append((event_type, payload))

    draft = AssistantStreamDraft(conv_id, emit)
    live_id = str(uuid.uuid4())
    done_id = str(uuid.uuid4())
    await draft.apply_subagent_event(
        "subagent_start",
        {
            "id": live_id,
            "parent_id": None,
            "role": "image",
            "depth": 1,
            "title": "Генерация изображения",
        },
    )
    await draft.apply_subagent_event(
        "subagent_start",
        {
            "id": done_id,
            "parent_id": None,
            "role": "document",
            "depth": 1,
            "title": "Разбор документа",
        },
    )
    await draft.apply_subagent_event(
        "subagent_done",
        {"id": done_id, "status": "failed", "summary": "worker error"},
    )
    cj = draft._content_json()
    active_ids = [str(x.get("id")) for x in (cj.get("active_subagents") or [])]
    assert live_id in active_ids
    assert done_id not in active_ids
    hist = cj.get("subagents") or []
    done_item = next((x for x in hist if str(x.get("id")) == done_id), None)
    assert done_item is not None
    assert done_item["status"] == "failed"
    assert done_item.get("summary") == "worker error"
    assert "run_id" not in done_item
    assert all(str(x.get("id")) != live_id for x in hist)


def test_ws_connected_includes_subagents(
    sync_client: TestClient,
    test_conv_title: str,
) -> None:
    conv_id = sync_api_create_conversation(sync_client, test_conv_title)["id"]
    live = {
        "id": "11111111-1111-1111-1111-111111111111",
        "role": "document",
        "status": "running",
        "title": "Разбор документа",
        "depth": 1,
    }
    fake_state = {
        "in_progress": True,
        "streaming_message_id": None,
        "phase": "tool",
        "active_tool": "spawn_subagent",
        "subagents": [live],
    }
    with patch(
        "app.api.websocket.get_generation_state",
        new=AsyncMock(return_value=fake_state),
    ):
        with sync_client.websocket_connect(f"/ws/{conv_id}") as ws:
            hello = ws.receive_json()
    assert hello["type"] == "connected"
    assert hello["in_progress"] is True
    assert hello["subagents"] == [live]
    assert hello["subagents"][0]["role"] == "document"
