"""MCP-инструменты для работы с документами."""

from __future__ import annotations

import asyncio
import logging

from fastmcp import FastMCP
from fastmcp.server.auth import require_scopes

from app.integrations.mcp_auth import (
    authorize_mcp_conversation,
    current_mcp_user_id,
)
from app.integrations.mcp_loop import run_on_main_loop

logger = logging.getLogger(__name__)


def register_document_tools(mcp: FastMCP) -> None:
    """Зарегистрировать extract_text с проверкой владельца беседы."""

    @mcp.tool(auth=require_scopes("conversation:read", "conversation:write"))
    async def extract_text(
        attachment_id: str,
        conversation_id: str,
        max_chars: int = 50000,
    ) -> str:
        """
        Извлечь текст вложения, принадлежащего указанной беседе.

        Args:
            attachment_id: UUID вложения из POST /api/upload.
            conversation_id: UUID вашей беседы, содержащей вложение.
            max_chars: Максимум символов в ответе.
        """
        owner_user_id = current_mcp_user_id()
        conversation_uuid = await authorize_mcp_conversation(
            conversation_id,
            owner_user_id,
        )
        logger.info("MCP extract_text")

        async def _run() -> str:
            from app.integrations.tool_executor import ToolExecutor

            executor = ToolExecutor(
                conversation_id=conversation_uuid,
                owner_user_id=owner_user_id,
                cancel_event=asyncio.Event(),
            )
            result = await executor.run(
                "extract_text",
                {"attachment_id": attachment_id, "max_chars": max_chars},
            )
            return result.content

        return await run_on_main_loop(_run())
