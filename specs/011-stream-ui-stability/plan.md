# Implementation Plan: Стабильный пузырь стрима и автоскрытие info-баннера

**Branch**: `011-stream-ui-stability` | **Date**: 2026-08-18 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/011-stream-ui-stability/spec.md`

## Summary

Точечный UI-фикс: (1) busy-пузырь с размышлениями/телом не возвращается в `waiting` — тело по DOM (`.message-reasoning` / bubble / images), не только по классу; узкий pill с `:not(:has(.message-reasoning))`; широкий busy без transition ширины/паддинга и без зависимости от `waiting`; тот же снимок progress не трогает classList; (2) `reasoning_delta` не скроллит ленту, если высота пузыря не выросла; (3) info-баннер прогрева автоскрывается ~4 с, leftover прячется после автопрогрева, повтор того же текста не рестартит анимацию; (4) зазор ответа ассистента (`margin-top`) постоянный на всём ходе и после settle — пузырь реплики оператора не прыгает; progress не скроллит ленту без роста высоты. Класс `has-reasoning-wait` не вводить.

## Technical Context

**Language/Version**: Python 3.11+, vanilla JS

**Primary Dependencies**: существующий UI чата (без новых библиотек)

**Storage**: N/A (нет схемы БД)

**Testing**: pytest CSS/JS-контракт (чтение файлов, без Selenium и без живого LLM/SD)

**Target Platform**: web-chat `:8090`

**Project Type**: монолит FastAPI + Jinja/vanilla JS

**Performance Goals**: без лишней прокрутки на каждый reasoning-токен и на каждый кадр progress без роста высоты

**Constraints**: не менять API/оркестратор/LLM/SD; waiting-pill 008 (`fit-content`) сохранить; не AUDIT-сплит `chat.js`

**Scale/Scope**: один оператор; JS + CSS + контрактные тесты; US3 — доработка приёмки, не новая фича 012

## Constitution Check

| Статья | Вердикт | Как соблюдаем |
|--------|---------|----------------|
| I Spec as source | PASS | Поведение из `spec.md`; код после plan/tasks |
| II As-is snapshots | PASS | 011 — новая фича поверх 000–010 |
| III LAN operator | PASS | UX пузыря/баннера важнее «оставить статус навсегда» |
| IV Layers | PASS | Только `static/` + pytest чтения файлов; api/services не трогаем |
| V No base64 in LLM | PASS | Контекст LLM не меняется |
| VI Tests | PASS | CSS/JS контракт pytest; изоляция HANDBOOK §14.4 (нет live cleanup) |
| VII Language | PASS | specs/ RU; код EN |
| VIII Ops | PASS | Не рестартим LLM/SD; после кода — `./restart.sh` |
| IX One feature | PASS | Активная `specs/011-stream-ui-stability` |

**Post-design re-check**: PASS. Нет новой сущности БД, нет микросервиса.

## Project Structure

### Documentation (this feature)

```text
specs/011-stream-ui-stability/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/stream-ui-stability.md
└── tasks.md
```

### Source Code (repository root)

```text
static/js/chat.js                        # showProgress waiting; showInfo auto-hide; progress scroll if height grew
static/js/chat-preload-models.js         # hide leftover info after ensureBeforeSend
static/js/chat/streaming-controller.js   # scroll only if bubble height grew
static/css/chat-messages.css             # stable assistant margin-top; no width/padding transition on wide busy
static/css/chat-layout.css               # error-banner animation already exists
tests/test_stream_ui_stability.py
```

## Complexity Tracking

Нет нарушений конституции.
