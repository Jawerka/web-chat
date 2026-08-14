"""Pydantic-модели аргументов инструментов LLM."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.config import settings


class _ToolArgsBase(BaseModel):
    model_config = ConfigDict(extra="allow")


class GenerateImageArgs(_ToolArgsBase):
    prompt: str
    negative_prompt: str | None = None
    width: int = 1024
    height: int = 1024
    steps: int | None = None
    cfg_scale: float | None = None
    sampler_name: str | None = None
    scheduler: str | None = None
    shift: float | None = None
    seed: int = Field(default_factory=lambda: settings.sd_seed)
    restore_faces: bool = False
    tiling: bool = False
    description: str = ""
    count: int = Field(default=1, ge=1, le=settings.sd_txt2img_max_n_iter)


class Img2ImgArgs(_ToolArgsBase):
    prompt: str
    init_image_url: str = ""
    attachment_id: str = ""
    negative_prompt: str | None = None
    width: int = 0
    height: int = 0
    steps: int | None = None
    cfg_scale: float | None = None
    sampler_name: str | None = None
    scheduler: str | None = None
    shift: float | None = None
    seed: int = Field(default_factory=lambda: settings.sd_seed)
    denoising_strength: float = Field(default=0.54, ge=0.2, le=0.92)
    denoising_strengths: list[float] | None = None
    resize_mode: int = 0
    restore_faces: bool = False
    tiling: bool = False
    description: str = ""


class UpscaleImagesArgs(_ToolArgsBase):
    file_urls: list[str]
    resize_mode: int = 0
    upscaling_resize: int = 2
    upscaling_resize_w: int = 512
    upscaling_resize_h: int = 512
    upscaler_1: str = "R-ESRGAN 4x+"
    upscaler_2: str = "None"


class GetGalleryArgs(_ToolArgsBase):
    limit: int = Field(default=20, ge=1, le=100)


class ExtractTextArgs(_ToolArgsBase):
    attachment_id: str
    max_chars: int = Field(default=50000, ge=1)


class SearchConversationDocumentsArgs(_ToolArgsBase):
    query: str
    top_k: int | None = Field(default=None, ge=1, le=10)


class SpawnSubagentArgs(_ToolArgsBase):
    role: str
    task: str
    brief: str | None = None
    attachment_ids: list[str] = Field(default_factory=list)
    image_urls: list[str] = Field(default_factory=list)
    urls: list[str] = Field(default_factory=list)


class FetchUrlArgs(_ToolArgsBase):
    url: str


class WebSearchArgs(_ToolArgsBase):
    query: str


_TOOL_SCHEMAS: dict[str, type[BaseModel]] = {
    "generate_image": GenerateImageArgs,
    "img2img": Img2ImgArgs,
    "upscale_images": UpscaleImagesArgs,
    "get_gallery": GetGalleryArgs,
    "extract_text": ExtractTextArgs,
    "search_conversation_documents": SearchConversationDocumentsArgs,
    "fetch_url": FetchUrlArgs,
    "web_search": WebSearchArgs,
    "spawn_subagent": SpawnSubagentArgs,
}


def validate_tool_arguments(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """
    Провалидировать аргументы инструмента.

    Returns:
        dict для передачи в обработчик (с дефолтами).

    Raises:
        ValueError: неизвестный инструмент или невалидные аргументы.
    """
    schema = _TOOL_SCHEMAS.get(name)
    if schema is None:
        raise ValueError(f"Неизвестный инструмент: {name}")
    try:
        return schema.model_validate(arguments or {}).model_dump()
    except Exception as exc:
        raise ValueError(f"Некорректные аргументы {name}: {exc}") from exc
