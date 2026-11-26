"""Матрица commit failures: Send/Regenerate, user/final/overflow (016/US3)."""

import asyncio
import uuid
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import event

from app.config import settings
from app.db import session as db_session
from app.db.models import MessageRole
from app.db.repositories import MediaAssetRepository, MessageRepository
from app.integrations.llm_client import LLMCompletion
from app.integrations.tool_executor import ToolExecutor, ToolResult
from app.services.agent import message_persister as persister
from app.services.agent import orchestrator as orchestrator_module
from app.services.media_service import MediaService
from tests.helpers import api_create_conversation, minimal_valid_png_bytes


@pytest.mark.parametrize("regenerate", [False, True])
@pytest.mark.parametrize("phase", ["user", "final", "overflow"])
async def test_commit_fault_never_acknowledges_unsaved_result(
    client, test_conv_title, tmp_path, monkeypatch, regenerate, phase
):
    presets = (await client.get("/api/presets")).json()
    image_preset = next(preset for preset in presets if preset["slug"] == "image_gen")
    conv = await api_create_conversation(client, test_conv_title, preset_id=image_preset["id"])
    cid = uuid.UUID(conv["id"])
    source_id, old_id = None, None
    if regenerate:
        async with db_session.async_session_factory() as session:
            repo = MessageRepository(session)
            user = await repo.create(
                conversation_id=cid, role=MessageRole.USER, content_text="old user"
            )
            old = await repo.create(
                conversation_id=cid, role=MessageRole.ASSISTANT, content_text="old answer"
            )
            source_id, old_id = user.id, old.id
            await session.commit()
    gen = tmp_path / "generated"
    gen.mkdir()
    path = gen / "fault-matrix.png"
    data = minimal_valid_png_bytes()
    path.write_bytes(data)
    for module in [
        "app.services.media_service",
        "app.services.media_registry",
        "app.integrations.media_utils",
    ]:
        monkeypatch.setattr(module + ".GENERATED_ROOT", gen)
    created = []

    async def image_tool(self, name, args):
        async with db_session.async_session_factory() as session:
            urls, _, ids = await MediaService(session).ingest_sd_output_files(
                "URL: /media/generated/fault-matrix.png", conversation_id=cid
            )
            await session.commit()
            created.extend(ids)
        return ToolResult(
            content="image saved", image_urls=urls, image_asset_ids=[str(i) for i in ids]
        )

    monkeypatch.setattr(ToolExecutor, "run", image_tool)
    monkeypatch.setattr(settings, "max_tool_rounds", 1 if phase == "overflow" else 2)
    llm = MagicMock()
    llm.parse_tool_arguments.return_value = {"prompt": "audit"}
    llm.complete_with_stream = AsyncMock(
        side_effect=[
            LLMCompletion(
                content=None,
                tool_calls=[
                    {
                        "id": "audit-image",
                        "type": "function",
                        "function": {"name": "generate_image", "arguments": '{"prompt":"audit"}'},
                    }
                ],
                finish_reason="tool_calls",
            ),
            LLMCompletion(content="final answer", finish_reason="stop"),
        ]
    )

    def fail(_):
        raise RuntimeError("injected " + phase + " commit")

    if phase == "user":
        original = orchestrator_module.open_turn_session
        first = True

        @asynccontextmanager
        async def fail_first_session():
            nonlocal first
            async with original() as session:
                if first:
                    first = False
                    event.listen(session.sync_session, "before_commit", fail, once=True)
                yield session

        monkeypatch.setattr(orchestrator_module, "open_turn_session", fail_first_session)
    else:
        original_done = persister.emit_turn_done

        async def fail_final_commit(session, *args, **kwargs):
            event.listen(session.sync_session, "before_commit", fail, once=True)
            return await original_done(session, *args, **kwargs)

        monkeypatch.setattr(persister, "emit_turn_done", fail_final_commit)
    events = []

    async def emit(kind, payload):
        if kind in ["ack", "done"]:
            events.append(kind)

    orchestrator = orchestrator_module.AgentOrchestrator(llm=llm)
    with pytest.raises(RuntimeError, match="injected"):
        if regenerate:
            await orchestrator.run_regenerate_turn(cid, source_id, emit, asyncio.Event())
        else:
            await orchestrator.run_conversation_turn(cid, "new request", [], emit, asyncio.Event())
    assert "done" not in events
    async with db_session.async_session_factory() as reader:
        if phase == "user":
            assert events == []
            assert path.read_bytes() == data
            assert created == []
            if old_id:
                assert await MessageRepository(reader).get_by_id(old_id) is not None
        else:
            assert events == ["ack"]
            assert len(created) == 1
            assert (await MediaAssetRepository(reader).get_by_id(created[0])).data == data
            assert not path.exists()  # Отдельная транзакция картинки уже сохранена.
