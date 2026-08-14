"""Обработчики инструментов для ToolRegistry."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.integrations.sd_tools import generate_image, get_gallery_async, upscale_images
from app.integrations.tools.registry import ToolRegistry

if TYPE_CHECKING:
    from app.integrations.tool_executor import ToolExecutor, ToolResult


async def handle_generate_image(executor: ToolExecutor, args: dict[str, Any]) -> ToolResult:
    return await executor._run_sd_image_tool(generate_image, args, "generate_image")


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
            get_gallery_async(limit=int(args.get("limit") or 20)),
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


async def handle_fetch_url(executor: ToolExecutor, args: dict[str, Any]) -> ToolResult:
    """Fetch public HTTP(S) page; SSRF-deny LAN/loopback; HTML→text fold."""
    import json

    import httpx

    from app.integrations.tool_executor import ToolResult
    from app.services.agent.subagent.ssrf import FetchUrlDenied
    from app.services.agent.subagent.web_fetch import fetch_url_page

    await executor._emit_tool_progress("fetch_url")
    url = str(args.get("url") or "").strip()

    async def _run() -> str:
        try:
            payload = await fetch_url_page(url)
            return json.dumps(payload, ensure_ascii=False)
        except FetchUrlDenied as exc:
            return json.dumps(
                {
                    "status": "rejected",
                    "error": exc.reason,
                    "detail": exc.detail,
                    "url": url,
                },
                ensure_ascii=False,
            )
        except httpx.TimeoutException:
            return json.dumps(
                {"status": "rejected", "error": "timeout", "url": url},
                ensure_ascii=False,
            )
        except httpx.HTTPError as exc:
            return json.dumps(
                {
                    "status": "rejected",
                    "error": "fetch_failed",
                    "detail": str(exc),
                    "url": url,
                },
                ensure_ascii=False,
            )

    try:
        text = await executor._with_tool_timeout("fetch_url", _run())
    except TimeoutError:
        return executor._tool_timeout_result("fetch_url")
    return ToolResult(content=text, image_urls=[])


async def handle_web_search(executor: ToolExecutor, args: dict[str, Any]) -> ToolResult:
    """Search via ddgs (default) or WEB_SEARCH_URL override; never invent results."""
    import json

    import httpx

    from app.integrations.tool_executor import ToolResult
    from app.services.agent.subagent.web_fetch import web_search_query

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


async def handle_spawn_subagent(executor: ToolExecutor, args: dict[str, Any]) -> ToolResult:
    """In-process spawn; returns folded JSON for the parent LLM (no MCP self-call)."""
    from app.config import settings
    from app.services.agent.subagent.limits import (
        SLOT_ACQUIRED,
        SLOT_CANCELLED,
        acquire_subagent_slot,
        child_depth,
        depth_exceeded,
        make_subagent_slot,
        slot_wait_timeout_sec,
    )
    from app.services.agent.subagent.roles import role_may_spawn
    from app.services.agent.subagent.runner import SubagentRunner

    await executor._emit_tool_progress("spawn_subagent")
    runner = SubagentRunner(llm=executor._llm, sd_webui_url=executor._sd_webui_url)
    parent_depth = int(executor._subagent_depth or 0)
    role = str(args.get("role") or "")
    task = str(args.get("task") or "")
    brief = args.get("brief")
    reject_kwargs = {
        "conversation_id": executor._conversation_id,
        "source_user_message_id": executor._source_user_message_id,
        "parent_run_id": executor._subagent_run_id,
        "parent_depth": parent_depth,
        "role": role,
        "task": task,
        "brief": brief,
    }

    if depth_exceeded(parent_depth):
        fold = await runner.reject_spawn(
            **reject_kwargs,
            emit=executor._emit,
            error="max_subagent_depth",
            summary=(
                f"Subagent depth {child_depth(parent_depth)} exceeds "
                f"maximum {settings.max_subagent_depth}"
            ),
        )
        return executor.tool_result_from_subagent_fold(fold)

    parent_role = executor._subagent_role or "general"
    if parent_depth > 0 and not role_may_spawn(parent_role, depth=parent_depth):
        fold = await runner.reject_spawn(
            **reject_kwargs,
            emit=executor._emit,
            error="spawn_not_allowed",
            summary="This subagent role cannot spawn another subagent",
        )
        return executor.tool_result_from_subagent_fold(fold)

    slot = executor._subagent_slot
    if slot is None:
        slot = make_subagent_slot()
        executor._subagent_slot = slot

    outcome = await acquire_subagent_slot(
        slot,
        timeout=slot_wait_timeout_sec(),
        cancel_event=executor._cancel_event,
    )
    if outcome != SLOT_ACQUIRED:
        if outcome == SLOT_CANCELLED:
            fold = await runner.reject_spawn(
                **reject_kwargs,
                emit=executor._emit,
                error="cancelled",
                summary="Cancelled while waiting for a subagent slot",
                status="cancelled",
            )
        else:
            fold = await runner.reject_spawn(
                **reject_kwargs,
                emit=executor._emit,
                error="slot_limit",
                summary="No free subagent slot (limit reached)",
            )
        return executor.tool_result_from_subagent_fold(fold)

    try:
        fold = await runner.run(
            conversation_id=executor._conversation_id,
            source_user_message_id=executor._source_user_message_id,
            parent_depth=parent_depth,
            parent_run_id=executor._subagent_run_id,
            role=role,
            task=task,
            brief=brief,
            attachment_ids=list(args.get("attachment_ids") or []),
            image_urls=list(args.get("image_urls") or []),
            urls=list(args.get("urls") or []),
            cancel_event=executor._cancel_event,
            emit=executor._emit,
            tool_state=executor._tool_state,
            slot=slot,
            slot_held=True,
            emit_progress=executor._emit_progress,
            emit_image=executor._emit_image,
            parent_tool_names=executor._parent_tool_names,
        )
        return executor.tool_result_from_subagent_fold(fold)
    finally:
        slot.release()


def build_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register("generate_image", handle_generate_image)
    registry.register("img2img", handle_img2img)
    registry.register("upscale_images", handle_upscale_images)
    registry.register("get_gallery", handle_get_gallery)
    registry.register("extract_text", handle_extract_text)
    registry.register("search_conversation_documents", handle_search_conversation_documents)
    registry.register("fetch_url", handle_fetch_url)
    registry.register("web_search", handle_web_search)
    registry.register("spawn_subagent", handle_spawn_subagent)
    return registry
