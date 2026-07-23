"""Обработчики инструментов для ToolRegistry."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.integrations.sd_tools import generate_image, get_gallery, upscale_images
from app.integrations.tools.registry import ToolRegistry
from app.services.job_queue import JobCancelled, ShutdownInProgress, heavy_job_queue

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
        text = await executor._with_tool_timeout(
            "get_gallery",
            heavy_job_queue.run_sync(
                get_gallery,
                limit=int(args.get("limit") or 20),
                cancel_event=executor._cancel_event,
                operation="get_gallery",
            ),
        )
    except TimeoutError:
        return executor._tool_timeout_result("get_gallery")
    except ShutdownInProgress:
        return ToolResult(
            content="Сервер завершает работу — запрос прерван.",
            image_urls=[],
        )
    except JobCancelled:
        return ToolResult(content="Генерация отменена", image_urls=[])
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


def build_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register("generate_image", handle_generate_image)
    registry.register("img2img", handle_img2img)
    registry.register("upscale_images", handle_upscale_images)
    registry.register("get_gallery", handle_get_gallery)
    registry.register("extract_text", handle_extract_text)
    return registry
