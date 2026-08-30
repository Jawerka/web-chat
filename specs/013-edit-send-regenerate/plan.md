# Implementation Plan: Правка реплики и перегенерация

**Branch**: `013-edit-send-regenerate` | **Date**: 2026-08-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/013-edit-send-regenerate/spec.md`

## Summary

Edit+Send для user-сообщения: после REST PATCH клиент MUST отправить WS `regenerate`. Блокировка `_sendInFlight` (006) не должна глотать вложенный regenerate того же жеста (`nestedFromSend`). Вложенный путь не снимает lock родителя. Пропуск regenerate — явная строка в журнале. Сервер и протокол не меняются.

## Technical Context

**Language/Version**: Python 3.11+, vanilla JS

**Primary Dependencies**: существующий UI чата (`send-controller`, `chat.js`, `chat-messages.js`)

**Storage**: N/A

**Testing**: pytest file-contract на JS (`tests/test_edit_resend_regenerate.py`); без Selenium, без LLM/SD

**Target Platform**: web-chat `:8090`

**Project Type**: монолит FastAPI + Jinja/vanilla JS

**Performance Goals**: без новых сетевых round-trip; один PATCH + один regenerate как сейчас по замыслу

**Constraints**: не менять REST PATCH / WS `regenerate`; не ослаблять FR-012 006; не расширять 012; не рестартить LLM/SD

**Scale/Scope**: точечные правки 3 JS-файлов + тест + уточнение Edge Case в 006 spec

## Constitution Check

| Статья | Вердикт | Как соблюдаем |
|--------|---------|----------------|
| I Spec as source | PASS | spec → plan/tasks → код |
| II As-is snapshots | PASS | 013 — новая фича поверх baseline |
| III LAN operator | PASS | один жест edit+send без тихого no-op |
| IV Layers | PASS | только `static/js/` |
| V No base64 in LLM | PASS | не затрагиваем |
| VI Tests | PASS | контрактный pytest FR-006 |
| VII Language | PASS | specs RU; код EN |
| VIII Ops | PASS | `./restart.sh` после JS |
| IX One feature | PASS | активная 013 |

**Post-design re-check**: PASS.

## Project Structure

### Documentation (this feature)

```text
specs/013-edit-send-regenerate/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/edit-send-regenerate.md
├── checklists/requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
static/js/chat/send-controller.js   # edit branch → _submitEdit (unchanged flow)
static/js/chat.js                   # _submitEdit → _runRegenerate nestedFromSend
static/js/chat-messages.js          # runRegenerate: nested lock + skip logs
tests/test_edit_resend_regenerate.py
specs/006-ops-hygiene/spec.md       # Edge Case: nested regenerate ≠ repeat click
```

## Complexity Tracking

Нет нарушений конституции.
