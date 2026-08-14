"""T017: SubagentRunner — пустая история родителя, persist SubagentRun."""

from __future__ import annotations

import asyncio
import json
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.db import session as db_session
from app.db.models import MessageRole
from app.db.repositories import MessageRepository, SubagentRunRepository
from app.integrations.llm_client import LLMCompletion
from app.services.agent.subagent.prompts import role_system_prompt
from app.services.agent.subagent.runner import SubagentRunner
from app.services.conversation_tool_state import ConversationToolState
from tests.helpers import api_create_conversation


@pytest.mark.asyncio
async def test_runner_fresh_messages_and_persists_run(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])

    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Parent history must not leak",
        )
        await session.commit()
        user_id = user_msg.id

    captured: dict = {}

    async def _complete(messages, **kwargs):
        captured["messages"] = messages
        captured["tools"] = kwargs.get("tools")
        return LLMCompletion(
            content="Worker done.",
            tool_calls=[],
            finish_reason="stop",
        )

    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={})
    mock_llm.complete = AsyncMock(side_effect=_complete)
    mock_llm.resolve_model = AsyncMock(return_value="test-model")

    runner = SubagentRunner(llm=mock_llm)
    fold = await runner.run(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        parent_depth=0,
        role="general",
        task="Do the isolated task",
        brief="Short brief only",
        cancel_event=asyncio.Event(),
        tool_state=ConversationToolState(),
    )
    assert fold["status"] == "succeeded"
    assert "trace_json" not in fold
    assert fold["depth"] == 1
    assert "Worker done" in fold["summary"]

    messages = captured["messages"]
    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert messages[0]["content"] == role_system_prompt("general")
    assert messages[1]["role"] == "user"
    assert "Do the isolated task" in messages[1]["content"]
    assert "Short brief only" in messages[1]["content"]
    serialized = json.dumps(messages, ensure_ascii=False)
    assert "Parent history must not leak" not in serialized

    async with db_session.async_session_factory() as session:
        runs = await SubagentRunRepository(session).list_by_conversation_and_user_message(
            conv_id,
            user_id,
        )
        assert len(runs) == 1
        assert runs[0].status == "succeeded"
        assert runs[0].trace_json is not None


def test_image_role_txt2img_preset_excludes_img2img() -> None:
    from app.integrations.tool_definitions import PRESET_TOOL_NAMES
    from app.services.agent.subagent.roles import IMAGE_TOOLS, get_role_profile

    profile = get_role_profile(
        "image",
        parent_tool_names=PRESET_TOOL_NAMES["image_gen"],
    )
    assert "generate_image" in profile.tool_names
    assert "upscale_images" in profile.tool_names
    assert "get_gallery" in profile.tool_names
    assert "img2img" not in profile.tool_names
    assert set(profile.tool_names) == set(IMAGE_TOOLS) - {"img2img"}


def test_image_role_img2img_preset_excludes_txt2img() -> None:
    from app.integrations.tool_definitions import PRESET_TOOL_NAMES
    from app.services.agent.subagent.roles import IMAGE_TOOLS, get_role_profile

    profile = get_role_profile(
        "image",
        parent_tool_names=PRESET_TOOL_NAMES["img2img"],
    )
    assert "img2img" in profile.tool_names
    assert "upscale_images" in profile.tool_names
    assert "generate_image" not in profile.tool_names
    assert "get_gallery" in profile.tool_names
    assert set(profile.tool_names) == set(IMAGE_TOOLS) - {"generate_image"}


def test_image_role_default_preset_full_image_tools() -> None:
    from app.integrations.tool_definitions import PRESET_TOOL_NAMES
    from app.services.agent.subagent.roles import IMAGE_TOOLS, get_role_profile

    profile = get_role_profile(
        "image",
        parent_tool_names=PRESET_TOOL_NAMES["default"],
    )
    assert profile.tool_names == IMAGE_TOOLS


def test_image_role_document_analysis_preset_full_image_tools() -> None:
    from app.integrations.tool_definitions import PRESET_TOOL_NAMES
    from app.services.agent.subagent.roles import IMAGE_TOOLS, get_role_profile

    profile = get_role_profile(
        "image",
        parent_tool_names=PRESET_TOOL_NAMES["document_analysis"],
    )
    assert profile.tool_names == IMAGE_TOOLS


def _image_asset() -> tuple[str, str]:
    asset_id = "22222222-2222-2222-2222-222222222222"
    return asset_id, f"/media/asset/{asset_id}"


def _mock_image_worker_llm(*, markdown: bool = True) -> MagicMock:
    asset_id, url = _image_asset()
    text = (
        f"Готово ![sunset]({url})"
        if markdown
        else "Generated one image."
    )
    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={"prompt": "sunset over sea"})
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
                            "arguments": '{"prompt": "sunset over sea"}',
                        },
                    }
                ],
                finish_reason="tool_calls",
            ),
            LLMCompletion(
                content=text,
                tool_calls=[],
                finish_reason="stop",
            ),
        ]
    )
    mock_llm.resolve_model = AsyncMock(return_value="test-model")
    return mock_llm


@pytest.mark.asyncio
async def test_image_role_tools_follow_conversation_preset(
    client,
    test_conv_title: str,
) -> None:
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

    captured: dict = {}

    async def _complete(messages, **kwargs):
        captured["tools"] = kwargs.get("tools")
        return LLMCompletion(content="ok", tool_calls=[], finish_reason="stop")

    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={})
    mock_llm.complete = AsyncMock(side_effect=_complete)
    mock_llm.resolve_model = AsyncMock(return_value="test-model")

    runner = SubagentRunner(llm=mock_llm)
    fold = await runner.run(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        parent_depth=0,
        role="image",
        task="Generate a sunset",
    )
    assert fold["status"] == "succeeded"
    names = {t["function"]["name"] for t in captured["tools"] or []}
    assert "generate_image" in names
    assert "img2img" not in names


@pytest.mark.asyncio
async def test_image_role_default_preset_has_generate_image(
    client,
    test_conv_title: str,
) -> None:
    """Default coordinator has no SD-gen; image-worker still gets full IMAGE_TOOLS."""
    conv = await api_create_conversation(
        client,
        test_conv_title,
        preset_slug="default",
    )
    conv_id = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Нарисуй Rainbow Dash",
        )
        await session.commit()
        user_id = user_msg.id

    captured: dict = {}

    async def _complete(messages, **kwargs):
        captured["tools"] = kwargs.get("tools")
        return LLMCompletion(content="ok", tool_calls=[], finish_reason="stop")

    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={})
    mock_llm.complete = AsyncMock(side_effect=_complete)
    mock_llm.resolve_model = AsyncMock(return_value="test-model")

    fold = await SubagentRunner(llm=mock_llm).run(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        parent_depth=0,
        role="image",
        task="Draw Rainbow Dash",
    )
    assert fold["status"] == "succeeded"
    names = {t["function"]["name"] for t in captured["tools"] or []}
    assert names >= {"generate_image", "img2img", "upscale_images", "get_gallery"}


@pytest.mark.asyncio
async def test_image_role_img2img_preset_conversation(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(
        client,
        test_conv_title,
        preset_slug="img2img",
    )
    conv_id = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Перерисуй",
        )
        await session.commit()
        user_id = user_msg.id

    captured: dict = {}

    async def _complete(messages, **kwargs):
        captured["tools"] = kwargs.get("tools")
        return LLMCompletion(content="ok", tool_calls=[], finish_reason="stop")

    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={})
    mock_llm.complete = AsyncMock(side_effect=_complete)
    mock_llm.resolve_model = AsyncMock(return_value="test-model")

    fold = await SubagentRunner(llm=mock_llm).run(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        parent_depth=0,
        role="image",
        task="Rework the attached image",
    )
    assert fold["status"] == "succeeded"
    names = {t["function"]["name"] for t in captured["tools"] or []}
    assert "img2img" in names
    assert "generate_image" not in names
    assert "get_gallery" in names


@pytest.mark.asyncio
async def test_image_role_emits_ws_and_fold_artifacts_without_markdown(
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

    asset_id, url = _image_asset()
    emitted: list[tuple[list[str], list[str] | None]] = []

    async def _fake_run(self, name: str, arguments: dict) -> ToolResult:
        assert name == "generate_image"
        return ToolResult(
            content=f"Изображение:\n  URL: {url}",
            image_urls=[url],
            image_asset_ids=[asset_id],
        )

    async def _emit_image(urls: list[str], asset_ids: list[str] | None = None) -> None:
        emitted.append((list(urls), list(asset_ids) if asset_ids else None))

    monkeypatch.setattr(ToolExecutor, "run", _fake_run)

    fold = await SubagentRunner(llm=_mock_image_worker_llm()).run(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        parent_depth=0,
        role="image",
        task="Generate sunset over sea",
        emit_image=_emit_image,
        tool_state=ConversationToolState(),
    )
    assert fold["status"] == "succeeded"
    assert "![](" not in fold["summary"]
    assert "![" not in fold["summary"]
    assert "trace_json" not in fold
    arts = fold.get("artifacts") or []
    assert arts
    assert arts[0]["kind"] == "image"
    assert asset_id in (arts[0].get("url") or "")
    assert arts[0].get("asset_id") == asset_id
    assert emitted
    assert any(asset_id in u for batch, _aids in emitted for u in batch)


@pytest.mark.asyncio
async def test_spawn_bubbles_image_urls_to_parent_tool_result(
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
            content_text="Нарисуй шар",
        )
        await session.commit()
        user_id = user_msg.id

    asset_id, url = _image_asset()
    emitted: list[list[str]] = []
    original_run = ToolExecutor.run

    async def _fake_run(self, name: str, arguments: dict) -> ToolResult:
        if name == "spawn_subagent":
            return await original_run(self, name, arguments)
        assert name == "generate_image"
        return ToolResult(
            content=f"URL: {url}",
            image_urls=[url],
            image_asset_ids=[asset_id],
        )

    async def _emit_image(urls: list[str], asset_ids: list[str] | None = None) -> None:
        emitted.append(list(urls))

    monkeypatch.setattr(ToolExecutor, "run", _fake_run)

    executor = ToolExecutor(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        cancel_event=asyncio.Event(),
        llm=_mock_image_worker_llm(),
        tool_state=ConversationToolState(),
        subagent_depth=0,
        emit_image=_emit_image,
    )
    result = await executor.run(
        "spawn_subagent",
        {"role": "image", "task": "Draw a red sphere"},
    )
    payload = json.loads(result.content)
    assert payload["status"] == "succeeded"
    assert payload["artifacts"]
    assert payload["artifacts"][0]["kind"] == "image"
    assert asset_id in result.image_urls[0]
    assert result.image_asset_ids == [asset_id]
    assert result.images_streamed is True
    assert emitted
    assert "![](" not in payload["summary"]


def test_runner_uses_shared_process_sd_semaphore() -> None:
    import inspect

    from app.services.agent.subagent import runner as runner_mod
    from app.services.agent.tool_call_handler import _SD_TOOL_SEMAPHORE

    source = inspect.getsource(runner_mod.SubagentRunner._execute_worker_tools)
    assert "from app.services.agent.tool_call_handler import _SD_TOOL_SEMAPHORE" in source
    assert "Semaphore(1)" not in source
    assert _SD_TOOL_SEMAPHORE._value in (0, 1)


@pytest.mark.asyncio
async def test_nested_generate_waits_on_shared_sd_semaphore(
    client,
    test_conv_title: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.integrations.tool_executor import ToolExecutor, ToolResult
    from app.services.agent.tool_call_handler import _SD_TOOL_SEMAPHORE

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
            content_text="Нарисуй",
        )
        await session.commit()
        user_id = user_msg.id

    asset_id, url = _image_asset()
    entered = asyncio.Event()

    async def _fake_run(self, name: str, arguments: dict) -> ToolResult:
        entered.set()
        return ToolResult(
            content=f"URL: {url}",
            image_urls=[url],
            image_asset_ids=[asset_id],
        )

    monkeypatch.setattr(ToolExecutor, "run", _fake_run)

    acquired = False
    task: asyncio.Task | None = None
    try:
        await _SD_TOOL_SEMAPHORE.acquire()
        acquired = True
        task = asyncio.create_task(
            SubagentRunner(llm=_mock_image_worker_llm(markdown=False)).run(
                conversation_id=conv_id,
                source_user_message_id=user_id,
                parent_depth=0,
                role="image",
                task="Generate",
                tool_state=ConversationToolState(),
            )
        )
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(entered.wait(), timeout=0.2)
        _SD_TOOL_SEMAPHORE.release()
        acquired = False
        fold = await asyncio.wait_for(task, timeout=5)
        assert entered.is_set()
        assert fold["status"] == "succeeded"
    finally:
        if acquired:
            _SD_TOOL_SEMAPHORE.release()
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


def _mock_document_extract_llm(attachment_id: str, *, dump_extract: bool = True) -> MagicMock:
    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(
        return_value={"attachment_id": attachment_id},
    )

    async def _complete(messages, **kwargs):
        has_tool = any(m.get("role") == "tool" for m in messages)
        if not has_tool:
            return LLMCompletion(
                content=None,
                tool_calls=[
                    {
                        "id": "call_doc",
                        "type": "function",
                        "function": {
                            "name": "extract_text",
                            "arguments": json.dumps({"attachment_id": attachment_id}),
                        },
                    }
                ],
                finish_reason="tool_calls",
            )
        tool_content = next(
            str(m.get("content") or "") for m in messages if m.get("role") == "tool"
        )
        text = tool_content if dump_extract else "The memo covers LAN chat architecture."
        return LLMCompletion(content=text, tool_calls=[], finish_reason="stop")

    mock_llm.complete = AsyncMock(side_effect=_complete)
    mock_llm.resolve_model = AsyncMock(return_value="test-model")
    return mock_llm


async def _create_text_attachment(
    *,
    conversation_id: uuid.UUID,
    name: str,
    text: str,
) -> uuid.UUID:
    from app.db.repositories import AttachmentRepository

    att_id = uuid.uuid4()
    async with db_session.async_session_factory() as session:
        repo = AttachmentRepository(session)
        await repo.create(
            attachment_id=att_id,
            original_name=name,
            mime_type="text/plain",
            size_bytes=len(text.encode("utf-8")),
            storage_path=f"uploads/test/{att_id}.txt",
            conversation_id=conversation_id,
        )
        att = await repo.get_by_id(att_id)
        assert att is not None
        await repo.update_extracted_text(att, text)
        await session.commit()
    return att_id


@pytest.mark.asyncio
async def test_document_role_exposes_search_tool(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Find the clause",
        )
        await session.commit()
        user_id = user_msg.id

    captured: dict = {}

    async def _complete(messages, **kwargs):
        captured["tools"] = kwargs.get("tools")
        return LLMCompletion(content="ok", tool_calls=[], finish_reason="stop")

    mock_llm = MagicMock()
    mock_llm.parse_tool_arguments = MagicMock(return_value={})
    mock_llm.complete = AsyncMock(side_effect=_complete)
    mock_llm.resolve_model = AsyncMock(return_value="test-model")

    fold = await SubagentRunner(llm=mock_llm).run(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        parent_depth=0,
        role="document",
        task="Search the attached memo",
    )
    assert fold["status"] == "succeeded"
    names = {t["function"]["name"] for t in captured["tools"] or []}
    assert names == {"extract_text", "search_conversation_documents"}


@pytest.mark.asyncio
async def test_document_fold_hides_long_extract_from_parent(
    client,
    test_conv_title: str,
) -> None:
    conv = await api_create_conversation(client, test_conv_title)
    conv_id = uuid.UUID(conv["id"])
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_id,
            role=MessageRole.USER,
            content_text="Summarize the huge file",
        )
        await session.commit()
        user_id = user_msg.id

    marker = "UNIQDOC42"
    blob = marker + ("W" * 40000)
    att_id = await _create_text_attachment(
        conversation_id=conv_id,
        name="huge.txt",
        text=blob,
    )

    fold = await SubagentRunner(llm=_mock_document_extract_llm(str(att_id))).run(
        conversation_id=conv_id,
        source_user_message_id=user_id,
        parent_depth=0,
        role="document",
        task="Summarize the attachment",
        attachment_ids=[str(att_id)],
        tool_state=ConversationToolState(),
    )
    encoded = json.dumps(fold, ensure_ascii=False)
    assert fold["status"] == "succeeded"
    assert "trace_json" not in fold
    assert blob not in encoded
    assert encoded.count("W") < 2000
    assert len(encoded) <= 4096
    assert fold["quotes"]
    assert all(len(q) <= 400 for q in fold["quotes"])
    arts = fold.get("artifacts") or []
    assert any(
        a.get("kind") == "document" and a.get("attachment_id") == str(att_id) for a in arts
    )


@pytest.mark.asyncio
async def test_document_extract_rejects_cross_conversation(
    client,
    test_conv_title: str,
) -> None:
    conv_a = await api_create_conversation(client, test_conv_title)
    conv_b = await api_create_conversation(client, f"{test_conv_title}-other")
    conv_a_id = uuid.UUID(conv_a["id"])
    conv_b_id = uuid.UUID(conv_b["id"])
    async with db_session.async_session_factory() as session:
        user_msg = await MessageRepository(session).create(
            conversation_id=conv_a_id,
            role=MessageRole.USER,
            content_text="Read the other chat file",
        )
        await session.commit()
        user_id = user_msg.id

    secret = "FOREIGN_SECRET_TEXT_99"
    att_id = await _create_text_attachment(
        conversation_id=conv_b_id,
        name="secret.txt",
        text=secret,
    )

    fold = await SubagentRunner(llm=_mock_document_extract_llm(str(att_id))).run(
        conversation_id=conv_a_id,
        source_user_message_id=user_id,
        parent_depth=0,
        role="document",
        task="Extract the foreign attachment",
        attachment_ids=[str(att_id)],
        tool_state=ConversationToolState(),
    )
    encoded = json.dumps(fold, ensure_ascii=False)
    assert secret not in encoded
    assert fold["status"] == "succeeded"
    assert "другой беседе" in encoded or "quotes" in fold


@pytest.mark.asyncio
async def test_search_conversation_documents_stays_in_conversation(
    client,
    test_conv_title: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.config import settings
    from app.db.repositories import DocumentChunkRepository
    from app.integrations.tool_executor import ToolExecutor

    monkeypatch.setattr(settings, "embedding_model", "")

    conv_a = await api_create_conversation(client, test_conv_title)
    conv_b = await api_create_conversation(client, f"{test_conv_title}-other")
    conv_a_id = uuid.UUID(conv_a["id"])
    conv_b_id = uuid.UUID(conv_b["id"])

    local_text = "Alpha neural networks live only in conversation A."
    foreign_text = "FOREIGN_SECRET_TEXT_99 belongs to conversation B."
    att_a = await _create_text_attachment(
        conversation_id=conv_a_id,
        name="local.txt",
        text=local_text,
    )
    att_b = await _create_text_attachment(
        conversation_id=conv_b_id,
        name="foreign.txt",
        text=foreign_text,
    )
    async with db_session.async_session_factory() as session:
        chunks = DocumentChunkRepository(session)
        await chunks.create_chunks(
            attachment_id=att_a,
            conversation_id=conv_a_id,
            chunks=[(0, local_text, None)],
        )
        await chunks.create_chunks(
            attachment_id=att_b,
            conversation_id=conv_b_id,
            chunks=[(0, foreign_text, None)],
        )
        await session.commit()

    executor = ToolExecutor(
        conversation_id=conv_a_id,
        tool_state=ConversationToolState(),
    )
    local = await executor.run(
        "search_conversation_documents",
        {"query": "neural networks", "top_k": 5},
    )
    payload = json.loads(local.content)
    assert payload.get("hits")
    assert all(h["attachment_id"] == str(att_a) for h in payload["hits"])
    assert "FOREIGN_SECRET_TEXT_99" not in local.content
    assert "quote" in payload["hits"][0]
    assert "score" in payload["hits"][0]

    foreign_q = await executor.run(
        "search_conversation_documents",
        {"query": "FOREIGN_SECRET_TEXT_99", "top_k": 5},
    )
    foreign_payload = json.loads(foreign_q.content)
    assert foreign_payload.get("hits") == []
    assert "FOREIGN_SECRET_TEXT_99" not in foreign_q.content
    assert str(att_b) not in foreign_q.content

