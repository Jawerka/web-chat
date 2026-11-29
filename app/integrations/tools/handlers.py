"""Обработчики инструментов для ToolRegistry."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.integrations.sd_tools import get_gallery_async, upscale_images
from app.integrations.tools.registry import ToolRegistry

if TYPE_CHECKING:
    from app.integrations.tool_executor import ToolExecutor, ToolResult


async def handle_generate_image(executor: ToolExecutor, args: dict[str, Any]) -> ToolResult:
    return await executor._generate_image(args)


async def handle_img2img(executor: ToolExecutor, args: dict[str, Any]) -> ToolResult:
    return await executor._img2img(args)


async def handle_upscale_images(executor: ToolExecutor, args: dict[str, Any]) -> ToolResult:
    return await executor._run_sd_image_tool(upscale_images, args, "upscale_images")


async def handle_get_gallery(executor: ToolExecutor, args: dict[str, Any]) -> ToolResult:
    from app.integrations.tool_executor import ToolResult

    await executor._emit_tool_progress("get_gallery")
    try:
        # На main loop: без heavy_job_queue и без asyncio.run (asyncpg loop binding).
        text = await executor._with_tool_timeout(
            "get_gallery",
            get_gallery_async(
                limit=int(args.get("limit") or 20),
                owner_user_id=executor._owner_user_id,
            ),
        )
    except TimeoutError:
        return executor._tool_timeout_result("get_gallery")
    return ToolResult(content=text, image_urls=[])


async def handle_extract_text(executor: ToolExecutor, args: dict[str, Any]) -> ToolResult:
    from app.integrations.tool_executor import ToolResult

    await executor._emit_tool_progress("extract_text")
    try:
        text = await executor._with_tool_timeout(
            "extract_text",
            executor._extract_text(args),
        )
    except TimeoutError:
        return executor._tool_timeout_result("extract_text")
    return ToolResult(content=text, image_urls=[])


async def handle_search_conversation_documents(
    executor: ToolExecutor,
    args: dict[str, Any],
) -> ToolResult:
    from app.integrations.tool_executor import ToolResult

    await executor._emit_tool_progress("search_conversation_documents")
    try:
        text = await executor._with_tool_timeout(
            "search_conversation_documents",
            executor._search_conversation_documents(args),
        )
    except TimeoutError:
        return executor._tool_timeout_result("search_conversation_documents")
    return ToolResult(content=text, image_urls=[])


async def handle_web_search(executor: ToolExecutor, args: dict[str, Any]) -> ToolResult:
    """Search via ddgs (default) or WEB_SEARCH_URL override; never invent results."""
    import json

    import httpx

    from app.integrations.tool_executor import ToolResult
    from app.services.web_search_service import web_search_query

    await executor._emit_tool_progress("web_search")
    query = str(args.get("query") or "").strip()

    async def _run() -> str:
        try:
            payload = await web_search_query(query)
            return json.dumps(payload, ensure_ascii=False)
        except httpx.TimeoutException:
            return json.dumps(
                {"status": "rejected", "error": "timeout", "query": query},
                ensure_ascii=False,
            )
        except httpx.HTTPStatusError as exc:
            code = int(exc.response.status_code) if exc.response is not None else 0
            err = "rate_limited" if code == 429 else "provider_error"
            return json.dumps(
                {
                    "status": "rejected",
                    "error": err,
                    "detail": str(exc),
                    "query": query,
                },
                ensure_ascii=False,
            )
        except httpx.HTTPError as exc:
            return json.dumps(
                {
                    "status": "rejected",
                    "error": "provider_error",
                    "detail": str(exc),
                    "query": query,
                },
                ensure_ascii=False,
            )

    try:
        text = await executor._with_tool_timeout("web_search", _run())
    except TimeoutError:
        return executor._tool_timeout_result("web_search")
    return ToolResult(content=text, image_urls=[])



def build_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register("generate_image", handle_generate_image)
    registry.register("img2img", handle_img2img)
    registry.register("upscale_images", handle_upscale_images)
    registry.register("get_gallery", handle_get_gallery)
    registry.register("extract_text", handle_extract_text)
    registry.register("search_conversation_documents", handle_search_conversation_documents)
    registry.register("web_search", handle_web_search)
    return registry
