"""Отмена молчащего транспорта и владение открытым ответом."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.integrations.llm_client import LLMClient


class SilentStream:
    def __init__(self, chunks=()):
        self.chunks = list(chunks)
        self.reading = asyncio.Event()
        self.read_finished = asyncio.Event()
        self.closed = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self.chunks:
            return self.chunks.pop(0)
        self.reading.set()
        try:
            await asyncio.Event().wait()
        finally:
            self.read_finished.set()

    async def close(self):
        self.closed = True


def make_client(stream):
    client = LLMClient()
    client.resolve_model = AsyncMock(return_value="fake")
    client._client = MagicMock()
    client._client.chat.completions.create = AsyncMock(return_value=stream)
    return client


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["resolve", "create", "read"])
async def test_cancel_silent_network_step(phase):
    stream = SilentStream()
    client = make_client(stream)
    entered, finished, cancel = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def blocked(*args, **kwargs):
        entered.set()
        try:
            await asyncio.Event().wait()
        finally:
            finished.set()

    if phase == "resolve":
        client.resolve_model = blocked
    elif phase == "create":
        client._client.chat.completions.create = blocked
    task = asyncio.create_task(client.complete_with_stream([], cancel_event=cancel))
    try:
        await asyncio.wait_for(stream.reading.wait() if phase == "read" else entered.wait(), 0.5)
        cancel.set()
        result = await asyncio.wait_for(task, 0.5)
        assert result.content is None
        assert stream.closed == (phase == "read")
        assert stream.read_finished.is_set() if phase == "read" else finished.is_set()
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.asyncio
async def test_cancel_keeps_partial_response():
    delta = SimpleNamespace(
        content="часть",
        reasoning_content="мысль",
        tool_calls=[
            SimpleNamespace(
                index=0, id="call", function=SimpleNamespace(name="tool", arguments="{}")
            )
        ],
    )
    stream = SilentStream(
        [SimpleNamespace(choices=[SimpleNamespace(delta=delta, finish_reason=None)])]
    )
    client = make_client(stream)
    cancel = asyncio.Event()
    on_text, on_reasoning = AsyncMock(), AsyncMock()
    task = asyncio.create_task(
        client.complete_with_stream(
            [], cancel_event=cancel, on_text_delta=on_text, on_reasoning_delta=on_reasoning
        )
    )
    try:
        await asyncio.wait_for(stream.reading.wait(), 0.5)
        cancel.set()
        result = await asyncio.wait_for(task, 0.5)
        assert result.content == "часть" and result.reasoning == "мысль"
        assert result.tool_calls[0]["function"] == {"name": "tool", "arguments": "{}"}
        on_text.assert_awaited_once_with("часть")
        on_reasoning.assert_awaited_once_with("мысль")
        assert stream.closed and stream.read_finished.is_set()
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.asyncio
async def test_external_cancel_closes_stream():
    stream = SilentStream()
    task = asyncio.create_task(make_client(stream).complete_with_stream([]))
    await asyncio.wait_for(stream.reading.wait(), 0.5)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert stream.closed and stream.read_finished.is_set()


@pytest.mark.asyncio
async def test_pre_cancel_does_not_open_request():
    stream = SilentStream()
    client = make_client(stream)
    cancel = asyncio.Event()
    cancel.set()
    result = await asyncio.wait_for(client.complete_with_stream([], cancel_event=cancel), 0.5)
    assert result.content is None
    client.resolve_model.assert_not_awaited()
    client._client.chat.completions.create.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("callback_error", [False, True])
async def test_normal_and_callback_error_close_stream(callback_error):
    delta = SimpleNamespace(content="ok", reasoning_content=None, tool_calls=None)
    stream = SilentStream(
        [SimpleNamespace(choices=[SimpleNamespace(delta=delta, finish_reason="stop")])]
    )

    # Обычный конечный итератор вместо молчащего последнего read.
    async def finite():
        yield stream.chunks[0]

    iterator = finite()
    stream.__class__ = type(
        "FiniteStream", (SilentStream,), {"__anext__": lambda self: anext(iterator)}
    )
    callback = AsyncMock(side_effect=ValueError("callback")) if callback_error else AsyncMock()
    if callback_error:
        with pytest.raises(ValueError, match="callback"):
            await make_client(stream).complete_with_stream([], on_text_delta=callback)
    else:
        result = await make_client(stream).complete_with_stream([], on_text_delta=callback)
        assert result.content == "ok" and result.finish_reason == "stop"
    assert stream.closed


@pytest.mark.asyncio
@pytest.mark.parametrize("external", [False, True])
async def test_response_created_during_cancellation_is_closed(external):
    stream = SilentStream()
    client = make_client(stream)
    entered, cancel = asyncio.Event(), asyncio.Event()

    async def create(*args, **kwargs):
        entered.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            # Заголовки ответа успели прийти одновременно с отменой ожидания.
            return stream

    client._client.chat.completions.create = create
    task = asyncio.create_task(client.complete_with_stream([], cancel_event=cancel))
    await asyncio.wait_for(entered.wait(), 0.5)
    if external:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    else:
        cancel.set()
        assert (await asyncio.wait_for(task, 0.5)).content is None
    assert stream.closed


@pytest.mark.asyncio
async def test_sdk_closes_actual_httpx_response_on_silent_sse_cancel():
    import httpx
    from openai import AsyncOpenAI

    entered, read_finished, closed, cancel = (asyncio.Event() for _ in range(4))

    class SilentBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            entered.set()
            try:
                await asyncio.Event().wait()
                yield b""
            finally:
                read_finished.set()

        async def aclose(self):
            closed.set()

    async def handler(request):
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, stream=SilentBody()
        )

    client = LLMClient(base_url="http://mock/v1")
    await client._client.close()
    client._client = AsyncOpenAI(
        base_url="http://mock/v1",
        api_key="fake",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    task = asyncio.create_task(client.complete_with_stream([], model="mock", cancel_event=cancel))
    try:
        await asyncio.wait_for(entered.wait(), 2.0)
        cancel.set()
        assert (await asyncio.wait_for(task, 2.0)).content is None
        assert closed.is_set() and read_finished.is_set()
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await client._client.close()
