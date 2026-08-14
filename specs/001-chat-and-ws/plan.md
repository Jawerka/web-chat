# Implementation Plan: Чат и WebSocket (as-is)

**Branch**: `001-chat-and-ws` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

## Summary

Зафиксировать фактический чат: Jinja2 UI, REST бесед, WS `/ws/{conversation_id}`, пресеты, `@alias`, корзина. Код не менять; артефакты — карта how-it-works для будущих spec-first правок.

## Technical Context

**Language/Version**: Python 3.11+ / vanilla JS (существующий стек)

**Primary Dependencies**: FastAPI, WebSocket, SQLAlchemy async, Jinja2

**Storage**: PostgreSQL `conversations`, `messages`, `presets`, `prompt_macros`

**Testing**: существующие `tests/test_websocket.py` и связанные; новые тесты не пишем

**Target Platform**: браузер LAN → `:8090`

**Project Type**: монолит web UI + API

**Performance Goals**: стриминг токенов без перезагрузки страницы; resume после F5

**Constraints**: docs-only; `PUBLIC_BASE_URL` должен совпадать с URL браузера (картинки в пузыре)

**Scale/Scope**: один оператор, несколько бесед

## Constitution Check

| Статья | Вердикт |
|--------|---------|
| I Spec-first | PASS — снимок, не патч мимо спеки |
| II As-is | PASS — описывает текущий UI/WS |
| III LAN | PASS |
| IV Layers | PASS — WS вызывает оркестратор, цикл tools не в роутере |
| V No base64 | PASS — UI показывает URL, не markdown-картинки в тексте |
| VI Tests | PASS — поведение не меняем |
| VII Language | PASS |
| VIII Ops | PASS — без рестарта LLM/SD |
| IX One feature | PASS |

Post-design: PASS.

## Project Structure

```text
templates/chat.html
static/js/chat.js, chat-ws.js, chat-composer.js, chat-conversations.js,
         chat-messages.js, chat-presets.js, prompt-macros.js, …
app/api/pages.py          GET /
app/api/websocket.py      /ws/{conversation_id}
app/api/ws_events.py      progress, generation_update, /ws/events
app/api/conversations.py  REST бесед, trash, export
app/api/messages.py
app/api/presets.py
app/api/prompt_macros.py
app/api/search.py
templates/macros.html     GET /macros
```

**Structure Decision**: существующий монолит. Implement 001 = только `specs/001-chat-and-ws/**`.

## Complexity Tracking

Нет нарушений.
