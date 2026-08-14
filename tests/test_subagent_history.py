"""T014: GET /messages сверяет content_json.subagents с учётом (FR-009)."""

from __future__ import annotations

import json
import uuid

import pytest

from app.db import session as db_session
from app.db.models import Message, MessageRole, SubagentRunStatus
from app.db.repositories import MessageRepository, SubagentRunRepository
from app.services.message_builder import history_to_llm_messages, message_to_llm_dict
from tests.helpers import api_create_conversation

_HISTORY_STATUS_ENUM = frozenset({"succeeded", "failed", "cancelled", "rejected"})
_HISTORY_ROLE_ENUM = frozenset({"image", "document", "web", "general"})
_FAKE_RUN_ID = "11111111-1111-1111-1111-111111111111"


def _assistant_row(payload: list[dict]) -> dict:
    rows = [row for row in payload if row.get("role") == "assistant"]
    assert rows, payload
    return rows[0]


def _badge_items(row: dict) -> list:
    cj = row.get("content_json") or {}
    raw = cj.get("subagents")
    return raw if isinstance(raw, list) else []


def _assert_no_history_badge(row: dict) -> None:
    assert "subagents" not in row
    items = _badge_items(row)
    assert items == []


def _assert_badge_contract(item: dict) -> None:
    assert "id" in item
    assert "run_id" not in item
    uuid.UUID(str(item["id"]))
    assert item["role"] in _HISTORY_ROLE_ENUM
    assert item["status"] in _HISTORY_STATUS_ENUM
    assert "trace_json" not in item
    assert "task" not in item
    assert "brief" not in item
    dumped = json.dumps(item)
    assert "trace_json" not in dumped


async def _seed_turn(
    conv_id: uuid.UUID,
    *,
    assistant_json: dict | None,
    insert_run: bool,
    run_status: str = SubagentRunStatus.SUCCEEDED.value,
    run_role: str = "image",
    summary: str | None = "Сгенерировано 1 изображение.",
    with_tool: bool = False,
    trace_json: dict | None = None,
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID | None]:
    async with db_session.async_session_factory() as session:
        msg_repo = MessageRepository(session)
        user = await msg_repo.create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Please delegate",
        )
        if with_tool:
            await msg_repo.create(
                conversation_id=conv_id,
                role=MessageRole.TOOL,
                content_text="folded coordinator tool",
                content_json={"tool_call_id": "c1"},
            )
        assistant = await msg_repo.create(
            conversation_id=conv_id,
            role=MessageRole.ASSISTANT,
            content_text="Запустил субагента и нарисовал закат.",
            content_json=assistant_json,
        )
        run_id: uuid.UUID | None = None
        if insert_run:
            run_repo = SubagentRunRepository(session)
            run = await run_repo.create(
                conversation_id=conv_id,
                source_user_message_id=user.id,
                depth=1,
                role=run_role,
                task="SECRET_TASK_MUST_NOT_LEAK",
                status=run_status,
            )
            await run_repo.update_status(
                run,
                run_status,
                result_summary=summary,
                trace_json=trace_json or {"secret": "TRACE_MUST_NOT_LEAK"},
            )
            run_id = run.id
        await session.commit()
        return user.id, assistant.id, run_id


async def _reload_content_json(message_id: uuid.UUID) -> dict:
    async with db_session.async_session_factory() as session:
        msg = await MessageRepository(session).get_by_id(message_id)
        assert msg is not None
        return dict(msg.content_json or {})


@pytest.mark.asyncio
async def test_get_messages_no_runs_drops_succeeded_snapshot(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    _user_id, assistant_id, _run_id = await _seed_turn(
        conv_id,
        assistant_json={
            "subagents": [
                {
                    "id": _FAKE_RUN_ID,
                    "role": "image",
                    "status": "succeeded",
                    "title": "Генерация изображения",
                    "summary": "Сгенерировано 1 изображение.",
                    "depth": 1,
                }
            ]
        },
        insert_run=False,
    )

    resp = await client.get(f"/api/conversations/{conv_id}/messages")
    assert resp.status_code == 200
    row = _assistant_row(resp.json())
    assert row["id"] == str(assistant_id)
    _assert_no_history_badge(row)

    stored = await _reload_content_json(assistant_id)
    assert stored.get("subagents")
    assert stored["subagents"][0]["status"] == "succeeded"
    assert stored["subagents"][0]["id"] == _FAKE_RUN_ID


@pytest.mark.asyncio
async def test_get_messages_runs_fill_empty_snapshot(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    _user_id, assistant_id, run_id = await _seed_turn(
        conv_id,
        assistant_json={"images": [], "image_asset_ids": []},
        insert_run=True,
        with_tool=True,
    )
    assert run_id is not None

    resp = await client.get(f"/api/conversations/{conv_id}/messages")
    assert resp.status_code == 200
    payload = resp.json()
    tool_rows = [row for row in payload if row.get("role") == "tool"]
    assert tool_rows
    _assert_no_history_badge(tool_rows[0])

    row = _assistant_row(payload)
    assert row["id"] == str(assistant_id)
    assert "subagents" not in row
    items = _badge_items(row)
    assert len(items) == 1
    item = items[0]
    _assert_badge_contract(item)
    assert item["id"] == str(run_id)
    assert item["role"] == "image"
    assert item["status"] == "succeeded"
    assert "TRACE_MUST_NOT_LEAK" not in json.dumps(item)
    assert "SECRET_TASK_MUST_NOT_LEAK" not in json.dumps(item)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "db_status",
    [
        SubagentRunStatus.FAILED.value,
        SubagentRunStatus.CANCELLED.value,
    ],
)
async def test_get_messages_db_status_wins_over_snapshot_success(
    client,
    test_conv_title: str,
    db_status: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    _user_id, assistant_id, run_id = await _seed_turn(
        conv_id,
        assistant_json=None,
        insert_run=True,
        run_status=db_status,
        run_role="document",
        summary="Не удалось извлечь текст.",
    )
    assert run_id is not None
    async with db_session.async_session_factory() as session:
        msg = await MessageRepository(session).get_by_id(assistant_id)
        assert msg is not None
        await MessageRepository(session).update_content(
            msg,
            content_text=msg.content_text or "",
            content_json={
                "subagents": [
                    {
                        "id": str(run_id),
                        "role": "document",
                        "status": "succeeded",
                        "title": "Разбор документа",
                        "summary": "Ложный успех.",
                        "depth": 1,
                    }
                ]
            },
        )
        await session.commit()

    resp = await client.get(f"/api/conversations/{conv_id}/messages")
    assert resp.status_code == 200
    row = _assistant_row(resp.json())
    items = _badge_items(row)
    assert len(items) == 1
    item = items[0]
    _assert_badge_contract(item)
    assert item["id"] == str(run_id)
    assert item["status"] == db_status
    assert item["status"] != "succeeded"

    stored = await _reload_content_json(assistant_id)
    assert stored["subagents"][0]["status"] == "succeeded"


def test_llm_history_omits_subagent_ui_cache() -> None:
    secret = "SUBAGENT_UI_CACHE_MUST_NOT_REACH_LLM"
    msg = Message(
        conversation_id=uuid.uuid4(),
        role=MessageRole.ASSISTANT,
        content_text="Готово, изображение в ленте.",
        content_json={
            "images": [],
            "subagents": [
                {
                    "id": _FAKE_RUN_ID,
                    "role": "image",
                    "status": "succeeded",
                    "summary": secret,
                    "trace_json": {"secret": secret},
                }
            ],
            "active_subagents": [
                {
                    "id": _FAKE_RUN_ID,
                    "role": "image",
                    "status": "running",
                    "detail": secret,
                }
            ],
        },
    )
    entry = message_to_llm_dict(msg)
    blob = json.dumps(entry)
    assert secret not in blob
    assert "subagents" not in blob
    assert "active_subagents" not in blob
    assert "trace_json" not in blob
    history_blob = json.dumps(history_to_llm_messages([msg]))
    assert secret not in history_blob
    assert "subagents" not in history_blob
    assert "active_subagents" not in history_blob
