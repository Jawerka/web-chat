# Implementation Plan: Медиа и SD (as-is)

**Branch**: `003-media-and-sd` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

## Summary

Зафиксировать раздачу `/media/asset/{id}` и `/llm`, галереи, SD WebUI API, img2img init pin, sd-bridge, from-image, WD14. Код не менять.

## Technical Context

**Language/Version**: Python 3.11+, vanilla JS gallery

**Primary Dependencies**: SD WebUI `--api`, PIL, AES-GCM для uploads gallery

**Storage**: `MediaAsset` BLOB; `data/uploads/`; `data/generated/` до ingest

**Testing**: существующие sd-bridge / from-image tests; не расширяем

**Target Platform**: web-chat `:8090`; SD `192.168.88.52:7860`

**Project Type**: монолит + внешний SD

**Performance Goals**: vision JPEG ≤ ~6 MB; SD timeout = `REQUEST_TIMEOUT`

**Constraints**: docs-only; trusted internal для LLM; не рестартить SD

**Scale/Scope**: галерея до ~1000 превью в UI

## Constitution Check

PASS I–IX. V (no base64) — центральная. III — не усложняем доступ к медиа сверх текущего auth.

## Project Structure

```text
app/api/media.py
app/api/gallery.py
app/api/gallery_uploads.py
app/api/upload.py
app/api/sd_bridge.py
app/api/conversation_import.py
app/integrations/sd_tools.py, img2img_service.py, sd_progress.py, sd_preview.py
app/integrations/wd_tagger_service.py
app/services/media_service.py, gallery_service.py
extensions/sd-webui-web-chat-bridge/
extensions/booru-web-chat/
static/js/gallery.js, gallery-sd-bridge.js, gallery-uploads.js
```

## Complexity Tracking

Нет нарушений.
