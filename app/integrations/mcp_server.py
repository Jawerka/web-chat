"""
Встроенный MCP-сервер (FastMCP, streamable-http) в фоновом потоке.

Порт по умолчанию: WEB_PORT + 1 (например 8091 при web 8090).
"""

from __future__ import annotations

import asyncio
import logging
import os
import socket
import threading
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from fastmcp import FastMCP
from fastmcp.server.auth import require_scopes

from app.config import settings
from app.integrations.document_tools import register_document_tools
from app.integrations.mcp_auth import (
    authorize_mcp_conversation,
    build_mcp_auth,
    current_mcp_user_id,
)
from app.integrations.mcp_loop import run_on_main_loop
from app.integrations.sd_tools import register_sd_tools
from app.logging_setup import restore_logging

logger = logging.getLogger(__name__)

mcp = FastMCP("web-chat", auth=build_mcp_auth())
register_sd_tools(mcp)
register_document_tools(mcp)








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
    owner_user_id: uuid.UUID | None = None,
) -> str:
    """Same in-process ToolExecutor path as chat; never HTTP to :8091."""
    from app.integrations.tool_executor import ToolExecutor

    executor = ToolExecutor(
        conversation_id=_optional_uuid(conversation_id),
        owner_user_id=owner_user_id,
        cancel_event=asyncio.Event(),
    )
    tool_result = await handler(executor, args)
    return tool_result.content


def register_network_tools(mcp_server: FastMCP) -> None:
    """Register direct document and web-search tools for MCP clients."""

    @mcp_server.tool(auth=require_scopes("conversation:read"))
    async def search_conversation_documents(
        query: str,
        conversation_id: str,
        top_k: int = 0,
    ) -> str:
        """
        Search document chunks in this conversation (RAG). Same-conversation only.

        Chat never calls this over HTTP; MCP clients share the same handler.
        """
        from app.integrations.tools.handlers import handle_search_conversation_documents

        owner_user_id = current_mcp_user_id()
        conversation_uuid = await authorize_mcp_conversation(
            conversation_id,
            owner_user_id,
        )
        payload: dict[str, Any] = {"query": query}
        if top_k > 0:
            payload["top_k"] = top_k
        logger.info("MCP search_conversation_documents")
        return await run_on_main_loop(
            _run_inprocess_handler(
                handle_search_conversation_documents,
                payload,
                conversation_id=str(conversation_uuid),
                owner_user_id=owner_user_id,
            ),
        )

    @mcp_server.tool(auth=require_scopes("web:search"))
    async def web_search(query: str) -> str:
        """
        Web search: built-in ddgs when WEB_SEARCH_URL is empty, else GET URL?q=.

        Returns JSON with status/query/provider/results. Never invents hits.
        Chat never calls this over HTTP; MCP clients share the same handler.
        """
        from app.integrations.tools.handlers import handle_web_search

        current_mcp_user_id()
        logger.info("MCP web_search")
        return await run_on_main_loop(_run_inprocess_handler(handle_web_search, {"query": query}))


register_network_tools(mcp)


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
    _restore = threading.Thread(
        target=_restore_logging_after_mcp_bind,
        args=(port,),
        name="mcp-logging-restore",
        daemon=True,
    )
    _restore.start()
    mcp.run(
        transport="streamable-http",
        host=settings.web_host,
        port=port,
        uvicorn_config={"log_config": None},
    )


def _restore_logging_after_mcp_bind(port: int) -> None:
    """Reapply app handlers after Uvicorn's in-process MCP server is ready."""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                restore_logging()
                return
        except OSError:
            time.sleep(0.1)


def start_mcp_background() -> threading.Thread:
    """
    Запустить MCP в фоновом daemon-потоке.

    Returns:
        Поток с запущенным MCP (завершится вместе с процессом).
    """
    thread = threading.Thread(target=_run_mcp, name="mcp-server", daemon=True)
    thread.start()
    return thread
