"""Проверка сохранности на отдельной PostgreSQL с искусственными данными."""

from __future__ import annotations

import asyncio
import io
import json
import os
import runpy
import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path


async def main() -> None:
    from PIL import Image
    from sqlalchemy import event

    from app.db import session as db
    from app.db.models import MessageRole
    from app.db.repositories import (
        ConversationRepository,
        MediaAssetRepository,
        MessageRepository,
        PresetRepository,
    )
    from app.integrations import media_utils
    from app.integrations.llm_client import LLMCompletion
    from app.services import media_registry, media_service
    from app.services.agent import message_persister as persister
    from app.services.agent_orchestrator import AgentOrchestrator

    await db.init_db()
    async with db.async_session_factory() as session:
        preset = await PresetRepository(session).get_default()
        conv = await ConversationRepository(session).create(
            title="[pytest] PostgreSQL persistence smoke", preset_id=preset.id
        )
        cid = conv.id
        await session.commit()
    cases = []
    buf = io.BytesIO()
    Image.new("RGB", (2, 2), "blue").save(buf, format="PNG")
    data = buf.getvalue()
    with tempfile.TemporaryDirectory(prefix="web-chat-pg-persistence-") as temp:
        gen = Path(temp)
        for module in [media_utils, media_registry, media_service]:
            module.GENERATED_ROOT = gen

        async def ingest(session, name):
            path = gen / name
            path.write_bytes(data)
            result = await media_registry.MediaRegistry(session).register_from_generated_file(path)
            return path, result.id

        async with db.async_session_factory() as session:
            path, aid = await ingest(session, "rollback.png")
            assert path.read_bytes() == data
            await session.rollback()
        async with db.async_session_factory() as reader:
            assert await MediaAssetRepository(reader).get_by_id(aid) is None
        assert path.read_bytes() == data
        cases.append("rollback preserves original")

        async with db.async_session_factory() as session:
            path, aid = await ingest(session, "commit.png")
            await session.commit()
        assert not path.exists()
        async with db.async_session_factory() as reader:
            assert (await MediaAssetRepository(reader).get_by_id(aid)).data == data
        cases.append("commit saves image and removes original")

        async with db.async_session_factory() as session:
            nested = await session.begin_nested()
            path, aid = await ingest(session, "nested.png")
            await nested.commit()
            assert path.read_bytes() == data
            await session.rollback()
        assert path.read_bytes() == data
        async with db.async_session_factory() as reader:
            assert await MediaAssetRepository(reader).get_by_id(aid) is None
        cases.append("savepoint commit does not delete original")

        async with db.async_session_factory() as session:
            path, aid = await ingest(session, "failed.png")
            message = await MessageRepository(session).create(
                conversation_id=cid, role=MessageRole.ASSISTANT, content_text="not durable"
            )
            mid = message.id

            def fail(_):
                raise RuntimeError("injected PostgreSQL commit failure")

            event.listen(session.sync_session, "before_commit", fail, once=True)
            emitted = []

            async def emit_failed(kind, payload):
                emitted.append(kind)

            try:
                await persister.emit_turn_done(session, cid, message, emit_failed, llm_client=None)
            except RuntimeError as exc:
                assert "injected" in str(exc)
            else:
                raise AssertionError("Injected commit failure was ignored")
            assert emitted == []
            await session.rollback()
        assert path.read_bytes() == data
        async with db.async_session_factory() as reader:
            assert await MediaAssetRepository(reader).get_by_id(aid) is None
            assert await MessageRepository(reader).get_by_id(mid) is None
        cases.append("commit failure keeps source and emits no done")

    title_finished = asyncio.Event()
    original = persister.open_turn_session

    @asynccontextmanager
    async def title_session():
        try:
            async with original() as session:
                yield session
        finally:
            title_finished.set()

    async def no_title(*args, **kwargs):
        return None

    persister.open_turn_session = title_session
    persister.maybe_generate_conversation_title = no_title

    class FakeLLM:
        async def complete_with_stream(self, *args, **kwargs):
            return LLMCompletion(content="durable PostgreSQL reply", finish_reason="stop")

    events = []

    async def emit(kind, payload):
        if kind not in ["ack", "done"]:
            return
        key = "user_message_id" if kind == "ack" else "assistant_message_id"
        async with db.async_session_factory() as reader:
            assert await MessageRepository(reader).get_by_id(uuid.UUID(payload[key])) is not None
        events.append(kind)

    agent = AgentOrchestrator(llm=FakeLLM(), sd_webui_url="http://127.0.0.1:9")
    await agent.run_conversation_turn(
        cid, "synthetic PostgreSQL request", [], emit, asyncio.Event()
    )
    await asyncio.wait_for(title_finished.wait(), 5)
    assert events == ["ack", "done"]
    cases.append("ack/done visible to independent PostgreSQL reader")
    await db.dispose_database()
    print(json.dumps({"backend": "postgresql", "cases_passed": cases, "production_used": False}))


if __name__ == "__main__":
    validation = runpy.run_path(str(Path(__file__).with_name("smoke-install.py")))
    url = os.environ["DATABASE_URL"]
    validation["validate_target"](url)
    if not url.startswith("postgresql"):
        raise RuntimeError("Эта приёмка требует отдельную PostgreSQL audit_smoke")
    os.environ["WEB_CHAT_DISABLE_LOG_FILE"] = "1"
    asyncio.run(main())
