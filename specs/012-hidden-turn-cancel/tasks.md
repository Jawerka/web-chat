---
description: "Исполняемый список задач 012-hidden-turn-cancel"
---

# Tasks: Скрытая отмена хода

**Input**: Design documents from `/specs/012-hidden-turn-cancel/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Обязательны (конституция VI). Чтение JS + unit Python, без Selenium, без живого LLM/SD.

**Organization**: По user stories spec.md. На этом хосте координатор implement — **1 воркер**.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: можно параллелить
- **[USx]**: фаза user story
- В описании — точный путь файла

## Path Conventions

Монолит: `static/`, `app/`, `tests/` от корня `/root/web-chat`.

---

## Phase 1: Setup

**Purpose**: Контрактный тест-файл; новая инфраструктура не нужна

- [X] T001 Add `tests/test_hidden_turn_cancel.py` (JS file-contract + TurnCancelled unit helpers)

---

## Phase 2: Foundational

Нет блокирующих задач: схема БД, auth, роутеры не меняются.

**Checkpoint**: Можно сразу US1

---

## Phase 3: User Story 1 - Ожидание не закрывается устаревшим статусом (Priority: P1) 🎯 MVP

**Goal**: Sync не вызывает `_completeGenerationUi` для оптимистичного стрима без `ack`; stale epoch игнорируется

**Independent Test**: `pytest tests/test_hidden_turn_cancel.py` (контракт JS US1)

### Tests

- [X] T002 [US1] In `tests/test_hidden_turn_cancel.py` assert `_syncActiveConversationFromServer` does not `_completeGenerationUi` when `_hasUnackedOptimisticSend`; epoch mismatch skips idle-complete

### Implementation

- [X] T003 [US1] In `static/js/chat.js` add `_generationSyncEpoch`, `_awaitingGenerationAck`, `_hasUnackedOptimisticSend`; skip idle `_completeGenerationUi` when unacked or epoch stale; clear awaiting on `onAck` / error / complete
- [X] T004 [US1] In `static/js/chat/streaming-controller.js` `startStreaming`: increment `_generationSyncEpoch` and set `_awaitingGenerationAck`

**Checkpoint**: US1 — тик sync не закрывает ход сразу после Send

---

## Phase 4: User Story 2 - Обрыв сокета не стирает неотправленную реплику (Priority: P1)

**Goal**: `_syncAfterReconnect` только на `onOpen`; force `loadMessages` сохраняет pending-send

**Independent Test**: контракт JS в том же pytest

### Tests

- [X] T005 [US2] In `tests/test_hidden_turn_cancel.py` assert `onReconnecting` does not call `_syncAfterReconnect`; `onOpen` does; `load` with `force` re-appends `[data-pending-send]`

### Implementation

- [X] T006 [US2] In `static/js/chat.js` remove `_syncAfterReconnect` from `onReconnecting`; keep it on `onOpen`; idle-complete in `_syncAfterReconnect` uses the same unacked/epoch guard as US1
- [X] T007 [US2] In `static/js/chat-messages.js` `load`: after `replaceChildren` restore pending-send (and temp stream row) if send is still unacked

**Checkpoint**: US1+US2

---

## Phase 5: User Story 3 - Отмена генерации картинки завершает ход (Priority: P2)

**Goal**: `JobCancelled` → `TurnCancelled`; handlers не глотают исключение

**Independent Test**: `pytest tests/test_sd_interrupt.py tests/test_hidden_turn_cancel.py`

### Tests

- [X] T008 [US3] In `tests/test_sd_interrupt.py` and `tests/test_hidden_turn_cancel.py` assert img2img/`_run_sd_image_tool` raise `TurnCancelled`; `execute_single_tool_call` re-raises it

### Implementation

- [X] T009 [US3] In `app/integrations/tool_executor.py` raise `TurnCancelled` from `JobCancelled` in img2img and `_run_sd_image_tool` (and `run()` safety net)
- [X] T010 [P] [US3] In `app/services/agent/tool_call_handler.py` and `app/services/agent/subagent/runner.py` re-raise `TurnCancelled` instead of wrapping as tool error text

**Checkpoint**: US3 — отмена SD = отмена хода

---

## Phase 6: Polish

- [X] T011 [P] Run `pytest -q tests/test_hidden_turn_cancel.py tests/test_sd_interrupt.py`
- [X] T012 Update `specs/README.md` and `docs/HANDBOOK.md` (client sync / SD cancel note)
- [X] T013 `./restart.sh` (не LLM/SD)

---

## Dependencies

- T001 → T002/T005/T008
- T003/T004 after T002
- T006/T007 after T005; T006 same files as T003 — sequential
- T009/T010 after T008
- T011 after code; T012/T013 after green tests
