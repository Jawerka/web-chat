# Implementation Plan: Картинки после перегенерации без F5

**Branch**: `014-regen-done-images` | **Date**: 2026-08-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/014-regen-done-images/spec.md`

## Summary

После `done` regenerate клиент MUST показать изображения в ленте без F5. Обычный Send уже идёт по fast-path (`assistantMessageId` + live stream); regenerate этот путь пропускает (`!hadRegenerate`) и завершает UI через `_completeGenerationUi` с хрупким `streamRow.messageId`. Плюс ложный `_awaitingGenerationAck` на весь regenerate. Фикс только клиентский: тот же finalize, сброс awaitingAck, `expectUserAck: false`, один `endStreaming`, retry sync картинок. Серверный порядок commit-после-done не меняем.

## Technical Context

**Language/Version**: Python 3.11+, vanilla JS

**Primary Dependencies**: существующий UI чата (`chat.js`, `chat-messages.js`, `streaming-controller.js`)

**Storage**: N/A (схема БД не меняется)

**Testing**: pytest file-contract на JS (`tests/test_regen_done_images.py`); без Selenium, без LLM/SD

**Target Platform**: web-chat `:8090`

**Project Type**: монолит FastAPI + Jinja/vanilla JS

**Performance Goals**: без новых сетевых round-trip кроме уже существующих GET `/messages`; retry 1–2× с короткой паузой (~150–250 мс)

**Constraints**: не менять WS `regenerate` / `done` / `image`; не ослаблять 012 для обычного Send; не расширять 013 (старт/lock); не рестартить LLM/SD; не переносить `session.commit()` перед `emit("done")`

**Scale/Scope**: точечные правки 3 JS-файлов + один pytest + quickstart § regen img2img

## Constitution Check

| Статья | Вердикт | Как соблюдаем |
|--------|---------|----------------|
| I Spec as source | PASS | spec → plan/tasks → код |
| II As-is snapshots | PASS | 014 — новая фича поверх baseline |
| III LAN operator | PASS | img2img без лишнего F5 |
| IV Layers | PASS | только `static/js/` |
| V No base64 in LLM | PASS | не затрагиваем |
| VI Tests | PASS | контрактный pytest FR-007 |
| VII Language | PASS | specs RU; код EN |
| VIII Ops | PASS | `./restart.sh` после JS |
| IX One feature | PASS | активная 014 |

**Post-design re-check**: PASS. Серверный commit-before-done отвергнут (research R4) — не раздуваем слой.

## Project Structure

### Documentation (this feature)

```text
specs/014-regen-done-images/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/regen-done-images.md
├── checklists/requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
static/js/chat.js                         # onTurnDone fast-path; onAck; _completeGenerationUi; retry sync
static/js/chat/streaming-controller.js    # startStreaming({ expectUserAck })
static/js/chat-messages.js                # runRegenerate: expectUserAck: false
tests/test_regen_done_images.py
```

## Complexity Tracking

Нет нарушений конституции.
