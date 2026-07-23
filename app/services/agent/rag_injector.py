"""RAG и macro context для system prompt."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import PromptMacro
from app.services.macro_search_service import apply_macro_context_to_system

logger = logging.getLogger(__name__)


async def apply_macros_and_rag_to_system(
    session: AsyncSession,
    *,
    conversation_id: Any,
    system_prompt: str,
    macro_context: str,
    user_text: str,
    all_macros: list[PromptMacro],
    document_rag: bool,
    log_prefix: str = "",
) -> tuple[str, list[dict[str, Any]] | None]:
    """Применить macro context и document RAG к system prompt."""
    system_prompt = await apply_macro_context_to_system(
        session,
        system_prompt,
        macro_context,
        user_text=user_text,
        all_macros=all_macros,
    )
    if macro_context == "full":
        logger.info(
            "%smacro_context=full: каталог %d макросов в system (лимит %d симв.)",
            log_prefix,
            len(all_macros),
            settings.macro_context_full_max_chars,
        )
    elif macro_context == "semantic":
        logger.info("%smacro_context=semantic: top-K по запросу пользователя", log_prefix)

    from app.services.document_rag_service import append_document_rag_to_system

    return await append_document_rag_to_system(
        session,
        conversation_id,
        user_text,
        system_prompt,
        client_enabled=document_rag,
    )
