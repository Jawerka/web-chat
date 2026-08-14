"""
Встроенный MCP-сервер (FastMCP, streamable-http) в фоновом потоке.

Порт по умолчанию: WEB_PORT + 1 (например 8091 при web 8090).
"""

from __future__ import annotations

import asyncio
import logging
import os
import threading
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from fastmcp import FastMCP
from sqlalchemy import select

from app.config import settings
from app.db.models import Message, MessageRole
from app.db.session import async_session_factory
from app.integrations.document_tools import register_document_tools
from app.integrations.sd_tools import register_sd_tools

logger = logging.getLogger(__name__)

mcp = FastMCP("web-chat")
register_sd_tools(mcp)
register_document_tools(mcp)


async def _spawn_subagent_inprocess(
    *,
    role: str,
    task: str,
    brief: str | None,
    attachment_ids: list[str],
    image_urls: list[str],
    urls: list[str],
    conversation_id: str | None,
    source_user_message_id: str | None,
) -> str:
    """Same in-process handler as chat; never HTTP to :8091."""
    from app.integrations.tool_executor import ToolExecutor
    from app.integrations.tools.handlers import handle_spawn_subagent

    conv_uuid: uuid.UUID | None = None
    if conversation_id:
        try:
            conv_uuid = uuid.UUID(conversation_id)
        except ValueError:
            conv_uuid = None
    src_uuid: uuid.UUID | None = None
    if source_user_message_id:
        try:
            src_uuid = uuid.UUID(source_user_message_id)
        except ValueError:
            src_uuid = None
    if conv_uuid is not None and src_uuid is None:
        async with async_session_factory() as session:
            result = await session.execute(
                select(Message.id)
                .where(
                    Message.conversation_id == conv_uuid,
                    Message.role == MessageRole.USER,
                )
                .order_by(Message.created_at.desc())
                .limit(1)
            )
            src_uuid = result.scalar_one_or_none()

    executor = ToolExecutor(
        conversation_id=conv_uuid,
        source_user_message_id=src_uuid,
        cancel_event=asyncio.Event(),
        subagent_depth=0,
    )
    tool_result = await handle_spawn_subagent(
        executor,
        {
            "role": role,
            "task": task,
            "brief": brief,
            "attachment_ids": attachment_ids,
            "image_urls": image_urls,
            "urls": urls,
        },
    )
    return tool_result.content


def register_spawn_subagent_tool(mcp_server: FastMCP) -> None:
    """Register spawn_subagent using the in-process chat handler."""

    @mcp_server.tool()
    def spawn_subagent(
        role: str,
        task: str,
        brief: str = "",
        attachment_ids: list[str] | None = None,
        image_urls: list[str] | None = None,
        urls: list[str] | None = None,
        conversation_id: str = "",
        source_user_message_id: str = "",
    ) -> str:
        """
        Launch an isolated in-process subagent. Returns folded JSON only.

        Chat never calls this over HTTP; MCP clients share the same handler.
        """
        logger.info("MCP spawn_subagent role=%s", role)
        return asyncio.run(
            _spawn_subagent_inprocess(
                role=role,
                task=task,
                brief=brief or None,
                attachment_ids=list(attachment_ids or []),
                image_urls=list(image_urls or []),
                urls=list(urls or []),
                conversation_id=conversation_id or None,
                source_user_message_id=source_user_message_id or None,
            )
        )


register_spawn_subagent_tool(mcp)


def _optional_uuid(value: str | None) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


async def _run_inprocess_handler(
    handler: Callable[..., Awaitable[Any]],
    args: dict[str, Any],
    *,
    conversation_id: str | None = None,
) -> str:
    """Same in-process ToolExecutor path as chat; never HTTP to :8091."""
    from app.integrations.tool_executor import ToolExecutor

    executor = ToolExecutor(
        conversation_id=_optional_uuid(conversation_id),
        cancel_event=asyncio.Event(),
        subagent_depth=0,
    )
    tool_result = await handler(executor, args)
    return tool_result.content


def register_subagent_network_tools(mcp_server: FastMCP) -> None:
    """Register fetch/search/web_search using the same in-process chat handlers."""

    @mcp_server.tool()
    def fetch_url(url: str) -> str:
        """
        Fetch a public HTTP(S) page as title+text. Denies LAN/loopback (SSRF).

        Chat never calls this over HTTP; MCP clients share the same handler.
        """
        from app.integrations.tools.handlers import handle_fetch_url

        logger.info("MCP fetch_url")
        return asyncio.run(_run_inprocess_handler(handle_fetch_url, {"url": url}))

    @mcp_server.tool()
    def search_conversation_documents(
        query: str,
        top_k: int = 0,
        conversation_id: str = "",
    ) -> str:
        """
        Search document chunks in this conversation (RAG). Same-conversation only.

        Chat never calls this over HTTP; MCP clients share the same handler.
        """
        from app.integrations.tools.handlers import handle_search_conversation_documents

        payload: dict[str, Any] = {"query": query}
        if top_k > 0:
            payload["top_k"] = top_k
        logger.info("MCP search_conversation_documents")
        return asyncio.run(
            _run_inprocess_handler(
                handle_search_conversation_documents,
                payload,
                conversation_id=conversation_id or None,
            )
        )

    @mcp_server.tool()
    def web_search(query: str) -> str:
        """
        Web search: built-in ddgs when WEB_SEARCH_URL is empty, else GET URL?q=.

        Returns JSON with status/query/provider/results. Never invents hits.
        Chat never calls this over HTTP; MCP clients share the same handler.
        """
        from app.integrations.tools.handlers import handle_web_search

        logger.info("MCP web_search")
        return asyncio.run(_run_inprocess_handler(handle_web_search, {"query": query}))


register_subagent_network_tools(mcp)


def _run_mcp() -> None:
    """Запуск MCP в текущем потоке (daemon)."""
    port = settings.effective_mcp_port
    os.environ["FASTMCP_PORT"] = str(port)
    logger.info(
        "MCP streamable-http на %s:%d/mcp (timeout=%ds)",
        settings.web_host,
        port,
        settings.mcp_timeout,
    )
    mcp.run(
        transport="streamable-http",
        host=settings.web_host,
        port=port,
    )


def start_mcp_background() -> threading.Thread:
    """
    Запустить MCP в фоновом daemon-потоке.

    Returns:
        Поток с запущенным MCP (завершится вместе с процессом).
    """
    thread = threading.Thread(target=_run_mcp, name="mcp-server", daemon=True)
    thread.start()
    return thread
