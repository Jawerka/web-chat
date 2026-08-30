# Implementation Plan: Скрытая отмена хода

**Branch**: `012-hidden-turn-cancel` | **Date**: 2026-08-25 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/012-hidden-turn-cancel/spec.md`

## Summary

Клиент не закрывает оптимистичный стрим по `generation-status.in_progress === false`, пока нет `ack`/`done`/`error` или жив `_pendingSendAttempt` / `[data-pending-send]`. Опрос, начатый до текущего Send, игнорируется (эпоха). `_syncAfterReconnect` только из `onOpen`. `loadMessages({ force: true })` не стирает pending-пузырь. `JobCancelled` в SD-tools → `TurnCancelled`; обработчики tools не глотают это исключение.

## Technical Context

**Language/Version**: Python 3.11+, vanilla JS

**Primary Dependencies**: существующий UI чата и `ToolExecutor` (без новых библиотек)

**Storage**: N/A (нет схемы БД)

**Testing**: pytest CSS/JS file-contract + unit на `JobCancelled`/`TurnCancelled` (без Selenium, без живого LLM/SD)

**Target Platform**: web-chat `:8090`

**Project Type**: монолит FastAPI + Jinja/vanilla JS

**Performance Goals**: не увеличивать частоту global sync; один счётчик эпохи на Send

**Constraints**: не менять REST `generation-status`; не AUDIT-сплит `chat.js`; не рестартить LLM/SD; обрыв WS по-прежнему не отменяет серверный ход

**Scale/Scope**: один оператор; точечные правки JS + tool cancel path

## Constitution Check

| Статья | Вердикт | Как соблюдаем |
|--------|---------|----------------|
| I Spec as source | PASS | Поведение из `spec.md`; код после plan/tasks |
| II As-is snapshots | PASS | 012 — новая фича поверх 000–011 |
| III LAN operator | PASS | UX «не глотать ход» важнее лишней перерисовки |
| IV Layers | PASS | UI в `static/`; отмена SD в `integrations/` + проброс в `services/agent` |
| V No base64 in LLM | PASS | Контекст LLM не меняется |
| VI Tests | PASS | Контракт JS + pytest отмены; изоляция HANDBOOK §14.4 |
| VII Language | PASS | specs/ RU; код EN |
| VIII Ops | PASS | Не рестартим LLM/SD; после кода — `./restart.sh` |
| IX One feature | PASS | Активная `specs/012-hidden-turn-cancel`; 011 закрыта |

**Post-design re-check**: PASS. Нет новой сущности БД, нет микросервиса.

## Project Structure

### Documentation (this feature)

```text
specs/012-hidden-turn-cancel/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/hidden-turn-cancel.md
└── tasks.md
```

### Source Code (repository root)

```text
static/js/chat.js                        # sync idle-complete guard; epoch; reconnect only onOpen
static/js/chat/send-controller.js        # bump epoch / awaiting ack on send
static/js/chat/streaming-controller.js   # epoch on startStreaming (send + regenerate)
static/js/chat-messages.js               # preserve pending-send on force reload
app/integrations/tool_executor.py        # JobCancelled → TurnCancelled
app/services/agent/tool_call_handler.py  # re-raise TurnCancelled
app/services/agent/subagent/runner.py    # re-raise TurnCancelled from worker tools
tests/test_hidden_turn_cancel.py
tests/test_sd_interrupt.py
```

## Complexity Tracking

Нет нарушений конституции.
