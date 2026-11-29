"""
Инструменты Stable Diffusion для MCP и in-process ToolExecutor (этап 5).

generate_image — txt2img через Automatic1111 WebUI API.
"""

from __future__ import annotations

import base64
import io
import json
import logging
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, TypeAlias

import requests
from fastmcp import FastMCP
from fastmcp.server.auth import require_scopes

from app.config import settings
from app.integrations.img2img_service import (
    Img2ImgRequest,
    PreparedInitImage,
    build_img2img_payload,
    encode_init_image_b64,
    format_generation_meta,
    normalize_denoising_strengths,
    pick_seed,
    prepare_init_image,
    resolve_output_dimensions,
    sanitize_llm_dimension,
    sd_error_message,
    validate_img2img_request,
)
from app.integrations.media_utils import (
    generated_media_url,
    generated_thumb_url,
    resolve_trusted_generated_source,
)
from app.integrations.runtime_config import resolve_sd_webui_url
from app.integrations.sd_backend import (
    SdBackendProfile,
    detect_sd_backend,
    invalidate_sd_backend_cache,
)
from app.integrations.sd_batch import SD_BATCH_SIZE, clamp_txt2img_n_iter
from app.integrations.sd_filename import extract_seed_from_parameters, save_sd_generated_image
from app.integrations.sd_http import SdUnavailableError, sd_post_json
from app.integrations.sd_modules_sync import sync_neo_modules_for_checkpoint
from app.integrations.sd_recipe import SdRecipe, resolve_sd_recipe
from app.integrations.sd_warmup import invalidate_sd_ready_cache
from app.services.job_queue import JobCancelled

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# Вызывается из потока SD после сохранения каждого варианта на диск (см. ToolExecutor).
Img2ImgVariantCallback: TypeAlias = Callable[[dict[str, str | int | float]], None]
GeneratedImageCallback: TypeAlias = Callable[[dict[str, str | int | float]], None]
CancelCheck: TypeAlias = Callable[[], bool]

_session: requests.Session | None = None


def get_sd_session() -> requests.Session:
    """Общая HTTP-сессия к SD WebUI."""
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({"Content-Type": "application/json"})
        if settings.sd_auth_user and settings.sd_auth_pass:
            _session.auth = (settings.sd_auth_user, settings.sd_auth_pass)
    return _session


def generate_image(
    prompt: str,
    negative_prompt: str | None = None,
    steps: int | None = None,
    width: int = 1024,
    height: int = 1024,
    cfg_scale: float | None = None,
    sampler_name: str | None = None,
    scheduler: str | None = None,
    shift: float | None = None,
    seed: int | None = None,
    restore_faces: bool = False,
    tiling: bool = False,
    description: str = "",
    count: int = 1,
    sd_webui_url: str | None = None,
    on_image_saved: GeneratedImageCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> str:
    """
    Сгенерировать изображение через SD WebUI (txt2img).

    Returns:
        Текстовый отчёт с URL (PUBLIC_BASE_URL/media/generated/...).
    """
    t0 = time.monotonic()
    sd_base = resolve_sd_webui_url(sd_webui_url)
    profile = _detect_sd_profile(sd_base)
    session = get_sd_session()
    if sync_neo_modules_for_checkpoint(session, sd_base, profile):
        profile = _detect_sd_profile(sd_base)
    recipe = resolve_sd_recipe(
        profile,
        {
            "steps": steps,
            "cfg_scale": cfg_scale,
            "sampler_name": sampler_name,
            "scheduler": scheduler,
            "negative_prompt": negative_prompt,
            "shift": shift,
        },
    )

    logger.info(
        "SD txt2img запрос: prompt=%r count=%d %dx%d steps=%d seed=%s url=%s",
        prompt[:80],
        clamp_txt2img_n_iter(count),
        width,
        height,
        recipe.steps,
        seed,
        sd_base,
    )

    if not (1 <= recipe.steps <= 150):
        raise ValueError("steps должен быть от 1 до 150")

    def _clamp_dim(value: int, default: int) -> int:
        """Привести размер к диапазону SD WebUI (768–2048, кратно 8)."""
        v = value if value else default
        v = max(768, min(2048, int(v)))
        return (v // 8) * 8

    width = _clamp_dim(width, settings.sd_width)
    height = _clamp_dim(height, settings.sd_height)
    if not (1 <= recipe.cfg_scale <= 30):
        raise ValueError("cfg_scale должен быть от 1 до 30")

    current_seed = pick_seed(seed)
    n_iter = clamp_txt2img_n_iter(count)

    base_payload: dict[str, object] = {
        "prompt": prompt,
        "negative_prompt": recipe.negative_prompt,
        "steps": recipe.steps,
        "width": width,
        "height": height,
        "cfg_scale": recipe.cfg_scale,
        "sampler_name": recipe.sampler_name,
        "scheduler": recipe.scheduler,
        "seed": current_seed,
        "n_iter": 1,
        "batch_size": SD_BATCH_SIZE,
        "tiling": tiling,
        "restore_faces": restore_faces,
    }
    if recipe.shift is not None:
        base_payload["distilled_cfg_scale"] = recipe.shift
    if recipe.clip_skip:
        base_payload["override_settings"] = {
            "CLIP_stop_at_last_layers": recipe.clip_skip,
        }

    url = f"{sd_base}/sdapi/v1/txt2img"
    results: list[dict[str, str | int]] = []
    for frame_no in range(n_iter):
        if cancel_check is not None and cancel_check():
            break
        payload = {**base_payload, "seed": (current_seed + frame_no) % (2**32)}
        try:
            resp = sd_post_json(
                session,
                url,
                payload,
                timeout=settings.request_timeout,
                operation="txt2img",
            )
        except SdUnavailableError:
            elapsed = time.monotonic() - t0
            invalidate_sd_backend_cache(sd_base)
            logger.error("SD txt2img недоступен за %.1fs (url=%s)", elapsed, url)
            raise
        except requests.HTTPError as exc:
            elapsed = time.monotonic() - t0
            invalidate_sd_backend_cache(sd_base)
            invalidate_sd_ready_cache(sd_base)
            logger.error(
                "SD txt2img HTTP ошибка за %.1fs: %s (url=%s)", elapsed, exc, url,
            )
            raise RuntimeError(f"SD txt2img: {sd_error_message(exc)}") from exc
        except requests.RequestException as exc:
            elapsed = time.monotonic() - t0
            invalidate_sd_backend_cache(sd_base)
            invalidate_sd_ready_cache(sd_base)
            logger.error(
                "SD txt2img ошибка за %.1fs: %s (url=%s)", elapsed, exc, url,
            )
            raise RuntimeError(
                f"SD txt2img: {sd_error_message(exc)}. "
                "Попробуйте «Загрузить модели» или перезапустите SD WebUI.",
            ) from exc

        data = resp.json()
        images_b64 = data.get("images") or []
        if not images_b64:
            if not results:
                raise RuntimeError("SD txt2img: WebUI не вернул изображений.")
            logger.warning("SD txt2img вернул пустой кадр %d/%d", frame_no + 1, n_iter)
            break

        response_info: dict[str, object] = {}
        try:
            raw_info = data.get("info")
            response_info = json.loads(raw_info) if isinstance(raw_info, str) else (
                raw_info if isinstance(raw_info, dict) else {}
            )
        except (json.JSONDecodeError, TypeError):
            response_info = {}
        frame_seeds = response_info.get("all_seeds")
        infotexts = response_info.get("infotexts")

        for image_no, img_b64 in enumerate(images_b64):
            actual_seed: int = (current_seed + frame_no + image_no) % (2**32)
            if isinstance(frame_seeds, list) and image_no < len(frame_seeds):
                try:
                    actual_seed = int(frame_seeds[image_no])
                except (TypeError, ValueError):
                    pass
            png_info_text = ""
            if isinstance(infotexts, list) and image_no < len(infotexts):
                png_info_text = str(infotexts[image_no] or "")
            if not png_info_text:
                try:
                    info_resp = session.post(
                        f"{sd_base}/sdapi/v1/png-info",
                        json={"image": f"data:image/png;base64,{img_b64}"},
                        timeout=settings.request_timeout,
                    )
                    info_resp.raise_for_status()
                    png_info_text = str(info_resp.json().get("info") or "")
                except requests.RequestException as exc:
                    logger.warning("png-info недоступен для кадра %d: %s", frame_no + 1, exc)

            filename, _thumb = save_sd_generated_image(
                img_b64,
                parameters_text=png_info_text,
                seed=actual_seed,
                description=description,
            )
            item: dict[str, str | int] = {
                "filename": filename,
                "url": generated_media_url(filename, absolute=True, for_llm=True),
                "seed": actual_seed,
                "parameters_text": png_info_text,
            }
            results.append(item)
            if on_image_saved is not None:
                on_image_saved(item)

        if cancel_check is not None and cancel_check():
            break

    lines = [
        (
            f"Готово {len(results)} из {n_iter}, остальные не удалось создать."
            if len(results) < n_iter
            else f"Генерация завершена ({len(results)} изображений)."
        ),
        f"Prompt: {prompt}",
        "",
    ]
    for i, item in enumerate(results, 1):
        lines.append(f"Изображение {i} (seed {item['seed']}):")
        lines.append(f"  URL: {item['url']}")
        parameters_text = str(item.get("parameters_text") or "")
        if parameters_text:
            lines.append(f"  Параметры: {parameters_text}")
        lines.append("")

    logger.info(
        "generate_image готово: %d файлов, total %.1fs",
        len(results),
        time.monotonic() - t0,
    )
    return "\n".join(lines)


def validate_upscaler(name: str, sd_webui_url: str | None = None) -> None:
    """Проверить, что upscaler доступен в SD WebUI."""
    sd_base = resolve_sd_webui_url(sd_webui_url)
    session = get_sd_session()
    resp = session.get(f"{sd_base}/sdapi/v1/upscalers", timeout=settings.request_timeout)
    resp.raise_for_status()
    available = [u["name"] for u in resp.json()]
    if name not in available:
        raise ValueError(f"Upscaler '{name}' не найден. Доступны: {available}")


def _save_img2img_outputs(
    *,
    images_b64: list[str],
    prepared: PreparedInitImage,
    current_seed: int,
    denoising_strength: float,
    png_params: str,
    info_text: str,
    png_info_text: str,
    description: str,
) -> list[dict[str, str | int | float]]:
    """Сохранить результаты одного POST /img2img."""
    results: list[dict[str, str | int | float]] = []
    parameters_text = png_info_text or png_params
    extra: dict[str, str] = {"Init image": prepared.source_name}
    if info_text and info_text != parameters_text:
        extra["info"] = info_text
    for img_b64 in images_b64:
        filename, thumb_name = save_sd_generated_image(
            img_b64,
            parameters_text=parameters_text,
            seed=current_seed,
            extra_text=extra,
            description=description,
        )

        item: dict[str, str | int | float] = {
            "filename": filename,
            "url": generated_media_url(filename, absolute=True, for_llm=True),
            "seed": current_seed,
            "denoising_strength": denoising_strength,
        }
        if thumb_name:
            item["thumb_url"] = generated_thumb_url(thumb_name)
        results.append(item)
    return results


def _detect_sd_profile(sd_base: str) -> SdBackendProfile:
    """Профиль WebUI; при сбое детекта — classic (как txt2img)."""
    try:
        # Пользователь мог сменить checkpoint непосредственно в WebUI после health.
        invalidate_sd_backend_cache(sd_base)
        return detect_sd_backend(sd_base)
    except Exception as exc:
        logger.warning("SD backend detect failed, classic recipe: %s", exc)
        return SdBackendProfile(
            flavor="classic",
            version="",
            preset="other",
            checkpoint="",
            supports_reload_checkpoint=True,
        )


def _post_img2img_once(
    *,
    prepared: PreparedInitImage,
    prompt: str,
    recipe: SdRecipe,
    out_w: int,
    out_h: int,
    seed: int,
    denoising_strength: float,
    restore_faces: bool,
    tiling: bool,
    resize_mode: int,
    description: str,
    sd_webui_url: str | None,
) -> tuple[list[dict[str, str | int | float]], str]:
    """Один запрос к SD img2img с заданным denoising_strength."""
    req = Img2ImgRequest(
        prompt=prompt,
        init_image_bytes=prepared.png_bytes,
        init_source_name=prepared.source_name,
        negative_prompt=recipe.negative_prompt,
        steps=recipe.steps,
        width=out_w,
        height=out_h,
        cfg_scale=recipe.cfg_scale,
        sampler_name=recipe.sampler_name,
        scheduler=recipe.scheduler,
        seed=seed,
        denoising_strength=denoising_strength,
        restore_faces=restore_faces,
        tiling=tiling,
        resize_mode=resize_mode,
        description=description,
        shift=recipe.shift,
        clip_skip=recipe.clip_skip,
    )
    validate_img2img_request(req)
    current_seed = pick_seed(seed)
    init_b64 = encode_init_image_b64(prepared.png_bytes)
    payload = build_img2img_payload(
        req,
        init_b64=init_b64,
        width=out_w,
        height=out_h,
        seed=current_seed,
    )

    sd_base = resolve_sd_webui_url(sd_webui_url)
    session = get_sd_session()
    url = f"{sd_base}/sdapi/v1/img2img"
    logger.info(
        "img2img: %dx%d denoise=%.2f resize_mode=%d init=%s prompt=%r",
        out_w,
        out_h,
        denoising_strength,
        resize_mode,
        prepared.source_name,
        prompt[:80],
    )
    try:
        resp = sd_post_json(
            session,
            url,
            payload,
            timeout=settings.request_timeout,
            operation="img2img",
        )
    except SdUnavailableError as exc:
        invalidate_sd_backend_cache(sd_base)
        logger.error("SD img2img недоступен (url=%s)", url)
        raise RuntimeError(str(exc)) from exc
    except requests.HTTPError as exc:
        invalidate_sd_backend_cache(sd_base)
        invalidate_sd_ready_cache(sd_base)
        msg = sd_error_message(exc)
        logger.error("SD img2img HTTP ошибка: %s (url=%s)", msg, url)
        raise RuntimeError(f"SD img2img: {msg}") from exc
    except requests.RequestException as exc:
        invalidate_sd_backend_cache(sd_base)
        invalidate_sd_ready_cache(sd_base)
        msg = sd_error_message(exc)
        logger.error("SD img2img ошибка: %s (url=%s)", msg, url)
        raise RuntimeError(f"SD img2img: {msg}") from exc

    data = resp.json()
    images_b64 = data.get("images", [])
    if not images_b64:
        logger.error("SD img2img: пустой images, keys=%s", list(data.keys()))
        raise RuntimeError("WebUI не вернул изображений")

    png_params, info_text = format_generation_meta(data)
    png_info_text = ""
    if info_text and not info_text.startswith("{"):
        png_info_text = info_text
    if not png_info_text and images_b64:
        try:
            info_resp = session.post(
                f"{sd_base}/sdapi/v1/png-info",
                json={"image": f"data:image/png;base64,{images_b64[0]}"},
                timeout=settings.request_timeout,
            )
            info_resp.raise_for_status()
            png_info_text = info_resp.json().get("info", "") or ""
        except requests.RequestException as exc:
            logger.warning("img2img png-info недоступен: %s", exc)

    items = _save_img2img_outputs(
        images_b64=images_b64,
        prepared=prepared,
        current_seed=current_seed,
        denoising_strength=denoising_strength,
        png_params=png_params,
        info_text=info_text,
        png_info_text=png_info_text,
        description=description,
    )
    return items, info_text or png_params


def img2img(
    prompt: str,
    init_image_url: str = "",
    *,
    init_image_bytes: bytes | None = None,
    init_source_name: str = "",
    negative_prompt: str | None = None,
    steps: int | None = None,
    width: int = 0,
    height: int = 0,
    cfg_scale: float | None = None,
    sampler_name: str | None = None,
    scheduler: str | None = None,
    shift: float | None = None,
    seed: int | None = None,
    denoising_strength: float = 0.54,
    denoising_strengths: list[float] | None = None,
    restore_faces: bool = False,
    tiling: bool = False,
    resize_mode: int = 0,
    description: str = "",
    sd_webui_url: str | None = None,
    on_variant_saved: Img2ImgVariantCallback | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> str:
    """
    img2img: доработка существующего изображения через SD WebUI.

    init_image_url — URL или имя файла (если bytes не переданы из ToolExecutor).
    width/height = 0 — размер как у исходника (после prepare_init_image).
    Короткая сторона init и результата нормализуется к settings.sd_img2img_short_side
    (1024); длинная ограничена DIM_MAX (2048). Для соотношений >2:1 короткая
    сторона может оказаться меньше 1024.
    denoising_strengths — несколько значений denoise с одним и тем же init (до 12).
    on_variant_saved — синхронный callback после каждого сохранённого варианта (для стрима в чат).
    Семплер/шаги/CFG/Shift/негатив: None или пустая строка — рецепт живого WebUI.
    """
    if not prompt.strip():
        raise ValueError("prompt не может быть пустым")
    if init_image_bytes is None:
        if not init_image_url.strip():
            raise ValueError("Укажите init_image_url или передайте init_image_bytes")
        init_path = resolve_trusted_generated_source(init_image_url)
        init_image_bytes = init_path.read_bytes()
        init_source_name = init_source_name or init_path.name

    sd_base = resolve_sd_webui_url(sd_webui_url)
    profile = _detect_sd_profile(sd_base)
    if sync_neo_modules_for_checkpoint(get_sd_session(), sd_base, profile):
        profile = _detect_sd_profile(sd_base)
    recipe = resolve_sd_recipe(
        profile,
        {
            "steps": steps,
            "cfg_scale": cfg_scale,
            "sampler_name": sampler_name,
            "scheduler": scheduler,
            "negative_prompt": negative_prompt,
            "shift": shift,
        },
    )

    strengths = normalize_denoising_strengths(denoising_strength, denoising_strengths)

    raw_w, raw_h = width, height
    width = sanitize_llm_dimension(width)
    height = sanitize_llm_dimension(height)
    if (raw_w, raw_h) != (width, height):
        logger.info(
            "img2img: размеры LLM %sx%s → %sx%s",
            raw_w,
            raw_h,
            width,
            height,
        )

    prepared = prepare_init_image(
        init_image_bytes,
        source_name=init_source_name,
    )
    out_w, out_h = resolve_output_dimensions(
        width,
        height,
        prepared.width,
        prepared.height,
    )

    t0 = time.monotonic()
    all_results: list[dict[str, str | int | float]] = []
    batch_seed = pick_seed(seed)
    last_meta = ""
    for ds in strengths:
        if cancel_check is not None and cancel_check():
            raise JobCancelled()
        try:
            items, last_meta = _post_img2img_once(
                prepared=prepared,
                prompt=prompt,
                recipe=recipe,
                out_w=out_w,
                out_h=out_h,
                seed=batch_seed,
                denoising_strength=ds,
                restore_faces=restore_faces,
                tiling=tiling,
                resize_mode=resize_mode,
                description=description,
                sd_webui_url=sd_webui_url,
            )
        except (RuntimeError, requests.RequestException) as exc:
            if cancel_check is not None and cancel_check():
                raise JobCancelled() from exc
            raise
        all_results.extend(items)
        if on_variant_saved:
            for item in items:
                on_variant_saved(item)

    denoise_label = (
        ", ".join(f"{v:g}" for v in strengths)
        if len(strengths) > 1
        else f"{strengths[0]:g}"
    )
    lines = [
        f"img2img завершён ({len(all_results)} изображений).",
        f"Prompt: {prompt}",
        f"Исходник: {prepared.source_name} ({prepared.width}×{prepared.height})",
        f"Выход: {out_w}×{out_h}, denoising_strength: {denoise_label}, resize_mode: {resize_mode}",
        "",
    ]
    for i, item in enumerate(all_results, 1):
        ds = item.get("denoising_strength")
        ds_note = f", denoise {ds:g}" if ds is not None else ""
        lines.append(f"Изображение {i} (seed {item['seed']}{ds_note}):")
        lines.append(f"  URL: {item['url']}")
        lines.append("")

    lines.extend(["--- Параметры генерации ---", last_meta])
    logger.info(
        "img2img готово за %.1fs (%d вариант(ов), init=%s)",
        time.monotonic() - t0,
        len(strengths),
        prepared.source_name,
    )
    return "\n".join(lines)


def upscale_images(
    file_urls: list[str],
    resize_mode: int = 0,
    upscaling_resize: int = 2,
    upscaling_resize_w: int = 512,
    upscaling_resize_h: int = 512,
    upscaler_1: str = "R-ESRGAN 4x+",
    upscaler_2: str = "None",
    sd_webui_url: str | None = None,
) -> str:
    """Апскейл изображений через /sdapi/v1/extra-single-image."""
    if not file_urls:
        return "Ошибка: не указаны файлы для апскейла."

    try:
        validate_upscaler(upscaler_1, sd_webui_url=sd_webui_url)
    except (ValueError, requests.RequestException) as exc:
        return f"Ошибка: {exc}"

    sd_base = resolve_sd_webui_url(sd_webui_url)
    session = get_sd_session()
    results: list[dict[str, str]] = []

    for url_or_path in file_urls:
        try:
            file_path = resolve_trusted_generated_source(url_or_path)
        except (ValueError, FileNotFoundError) as exc:
            return f"Ошибка: {exc}"

        original_name = file_path.name
        img_data = file_path.read_bytes()
        b64_image = base64.b64encode(img_data).decode("utf-8")

        minimal_payload = {
            "resize_mode": resize_mode,
            "upscaling_resize": upscaling_resize,
            "upscaler_1": upscaler_1,
            "image": b64_image,
        }
        full_payload = {
            **minimal_payload,
            "show_extras_results": True,
            "gfpgan_visibility": 0,
            "codeformer_visibility": 0,
            "codeformer_weight": 0,
            "upscaling_resize_w": upscaling_resize_w,
            "upscaling_resize_h": upscaling_resize_h,
            "upscaling_crop": True,
            "upscaler_2": upscaler_2,
            "extras_upscaler_2_visibility": 0,
            "upscale_first": False,
        }
        payloads = [minimal_payload]
        if upscaler_2 != "None" or resize_mode != 0:
            payloads.append(full_payload)

        upscaled_b64 = None
        last_error = None
        for payload in payloads:
            try:
                resp = sd_post_json(
                    session,
                    f"{sd_base}/sdapi/v1/extra-single-image",
                    payload,
                    timeout=settings.request_timeout,
                    operation="upscale",
                )
                data = resp.json()
                upscaled_b64 = data.get("image")
                if upscaled_b64:
                    break
                last_error = "WebUI не вернул изображение"
            except SdUnavailableError as exc:
                last_error = str(exc)
                break
            except requests.RequestException as exc:
                last_error = str(exc)

        if not upscaled_b64:
            return f"Ошибка апскейла для {url_or_path}: {last_error}"

        source_params = ""
        try:
            from PIL import Image as PILImage

            with PILImage.open(io.BytesIO(img_data)) as src_img:
                source_params = (src_img.info.get("parameters") or "").strip()
        except Exception:
            source_params = ""
        source_seed = extract_seed_from_parameters(source_params)
        filename, thumb_name = save_sd_generated_image(
            upscaled_b64,
            parameters_text=source_params,
            seed=source_seed,
            fallback_name=f"upscaled_{Path(original_name).stem}.png",
        )
        entry: dict[str, str] = {
            "filename": filename,
            "url": generated_media_url(filename, absolute=True, for_llm=True),
        }
        if thumb_name:
            entry["thumb_url"] = generated_thumb_url(thumb_name)
        results.append(entry)

    lines = [f"Апскейл завершён ({len(results)} изображений).", ""]
    for i, item in enumerate(results, 1):
        lines.append(f"Изображение {i}:")
        lines.append(f"  URL: {item['url']}")
        lines.append("")
    return "\n".join(lines)


def format_gallery_list(items: list) -> str:
    """Текстовый ответ get_gallery из уже загруженных GalleryItem."""
    if not items:
        return "Галерея пуста."

    lines = [f"Галерея ({len(items)} изображений):", ""]
    for item in items:
        src = "БД" if item.source == "db" else "диск"
        lines.append(f"  - {item.filename} ({item.size_kb} KB, {src})")
        lines.append(f"    URL: {item.url}")
    return "\n".join(lines)


def gallery_limit_cap(limit: int = 20) -> int:
    """Ограничить limit для get_gallery (1..100)."""
    return max(1, min(100, int(limit)))


async def get_gallery_async(
    limit: int = 20,
    *,
    owner_user_id: uuid.UUID | None = None,
) -> str:
    """Список изображений на текущем event loop (чат / MCP async path)."""
    from app.db.session import async_session_factory
    from app.services.gallery_service import list_gallery_images
    from app.services.request_user import RequestUser

    cap = gallery_limit_cap(limit)
    request_user = (
        RequestUser(id=owner_user_id, slug="mcp", display_name="MCP")
        if owner_user_id is not None
        else None
    )
    async with async_session_factory() as session:
        items = await list_gallery_images(session, limit=cap, request_user=request_user)
    if owner_user_id is not None:
        # Local generated files have no durable owner metadata and must not be
        # exposed through an authenticated user's MCP gallery.
        items = [item for item in items if item.source == "db"]
    return format_gallery_list(items)


def get_gallery(limit: int = 20) -> str:
    """
    Sync-обёртка для MCP/CLI, когда нет активного event loop.

    Внутри running loop вызывайте get_gallery_async / handle_get_gallery —
    иначе shared async engine (asyncpg) упадёт на чужом loop.
    """
    import asyncio

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(get_gallery_async(limit))
    raise RuntimeError(
        "get_gallery() cannot run inside an active event loop; "
        "use get_gallery_async() or handle_get_gallery"
    )


def register_sd_tools(mcp: FastMCP) -> None:
    """Register SD tools through the application's shared executor."""
    import asyncio

    from app.integrations.mcp_loop import run_on_main_loop
    from app.integrations.tool_executor import ToolExecutor

    async def _execute(
        name: str,
        arguments: dict[str, object],
        conversation_id: str,
    ) -> str:
        from app.integrations.mcp_auth import authorize_mcp_conversation, current_mcp_user_id

        owner_user_id = current_mcp_user_id()
        conversation_uuid = await authorize_mcp_conversation(conversation_id, owner_user_id)

        async def _run() -> str:
            cancel_event = asyncio.Event()
            executor = ToolExecutor(
                conversation_id=conversation_uuid,
                owner_user_id=owner_user_id,
                cancel_event=cancel_event,
            )
            try:
                result = await executor.run(name, arguments)
            except asyncio.CancelledError:
                cancel_event.set()
                raise
            return result.content

        return await run_on_main_loop(_run())

    @mcp.tool(auth=require_scopes("sd:run", "conversation:write"))
    async def generate_image_tool(
        prompt: str,
        conversation_id: str,
        negative_prompt: str | None = None,
        steps: int | None = None,
        width: int = 1024,
        height: int = 1024,
        cfg_scale: float | None = None,
        sampler_name: str | None = None,
        scheduler: str | None = None,
        shift: float | None = None,
        seed: int | None = None,
        restore_faces: bool = False,
        tiling: bool = False,
        description: str = "",
        count: int = 1,
    ) -> str:
        """Generate an image through the same executor and SD limit as chat."""
        return await _execute("generate_image", {
            "prompt": prompt, "negative_prompt": negative_prompt, "steps": steps,
            "width": width, "height": height, "cfg_scale": cfg_scale,
            "sampler_name": sampler_name, "scheduler": scheduler, "shift": shift,
            "seed": seed, "restore_faces": restore_faces, "tiling": tiling,
            "description": description, "count": count,
        }, conversation_id)

    @mcp.tool(auth=require_scopes("sd:run", "conversation:write"))
    async def img2img_tool(
        prompt: str,
        init_image_url: str,
        conversation_id: str,
        negative_prompt: str | None = None,
        steps: int | None = None,
        width: int = 0,
        height: int = 0,
        cfg_scale: float | None = None,
        sampler_name: str | None = None,
        scheduler: str | None = None,
        shift: float | None = None,
        seed: int | None = None,
        denoising_strength: float = 0.54,
        restore_faces: bool = False,
        tiling: bool = False,
        resize_mode: int = 0,
        description: str = "",
    ) -> str:
        """Edit an image through the shared executor and SD limit."""
        return await _execute("img2img", {
            "prompt": prompt, "init_image_url": init_image_url,
            "negative_prompt": negative_prompt, "steps": steps, "width": width,
            "height": height, "cfg_scale": cfg_scale, "sampler_name": sampler_name,
            "scheduler": scheduler, "shift": shift, "seed": seed,
            "denoising_strength": denoising_strength, "restore_faces": restore_faces,
            "tiling": tiling, "resize_mode": resize_mode, "description": description,
        }, conversation_id)

    @mcp.tool(auth=require_scopes("sd:run", "conversation:write"))
    async def upscale_images_tool(
        file_urls: list[str],
        conversation_id: str,
        resize_mode: int = 0,
        upscaling_resize: int = 2,
        upscaling_resize_w: int = 512,
        upscaling_resize_h: int = 512,
        upscaler_1: str = "R-ESRGAN 4x+",
        upscaler_2: str = "None",
    ) -> str:
        """Upscale local generated images through the shared executor."""
        return await _execute("upscale_images", {
            "file_urls": file_urls, "resize_mode": resize_mode,
            "upscaling_resize": upscaling_resize,
            "upscaling_resize_w": upscaling_resize_w,
            "upscaling_resize_h": upscaling_resize_h,
            "upscaler_1": upscaler_1, "upscaler_2": upscaler_2,
        }, conversation_id)

    @mcp.tool(auth=require_scopes("conversation:read"))
    async def get_gallery_tool(conversation_id: str, limit: int = 20) -> str:
        """List recent generated images on the application async lifecycle."""
        return await _execute("get_gallery", {"limit": int(limit)}, conversation_id)
