---
description: "Исполняемый список задач 013-edit-send-regenerate"
---

# Tasks: Правка реплики и перегенерация

**Input**: Design documents from `/specs/013-edit-send-regenerate/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Обязательны (FR-006). Контракт JS, без Selenium/LLM/SD.

**Organization**: По user stories spec.md. Один воркер на хосте.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: можно параллелить
- **[USx]**: фаза user story
- В описании — точный путь файла

## Path Conventions

Монолит: `static/`, `tests/` от корня `/root/web-chat`.

---

## Phase 1: Setup

- [X] T001 Add/extend `tests/test_edit_resend_regenerate.py` (edit→send, nested lock, skip log strings)

---

## Phase 2: Foundational

Нет блокирующих задач (схема БД, сервер не меняются).

---

## Phase 3: User Story 1 - Edit+Send запускает ход (Priority: P1) 🎯 MVP

**Goal**: PATCH user + WS regenerate в одном Send

**Independent Test**: pytest контракт + ручной quickstart § edit→Send

### Implementation

- [X] T002 [US1] In `static/js/chat.js` `_submitEdit`: after user PATCH call `_runRegenerate(messageId, { nestedFromSend: true })`
- [X] T003 [US1] In `static/js/chat-messages.js` `runRegenerate`: accept `nestedFromSend`; bypass `_sendInFlight` guard when true; log `Перегенерация user`

**Checkpoint**: edit→Send доходит до regenerate

---

## Phase 4: User Story 2 - Lock не глотает тот же жест (Priority: P1)

**Goal**: nested path не снимает родительский `_sendInFlight`

**Independent Test**: pytest asserts `nestedFromSend` does not clear parent lock in `finally`

### Implementation

- [X] T004 [US2] In `static/js/chat-messages.js` `runRegenerate`: when `nestedFromSend`, skip set/clear `_sendInFlight` and `syncSendState` for lock ownership
- [X] T005 [US2] In `specs/006-ops-hygiene/spec.md` Edge Cases: nested edit→send regenerate ≠ repeat Send (FR-012)

**Checkpoint**: US1+US2

---

## Phase 5: User Story 3 - Журнал пропуска (Priority: P2)

**Goal**: явные warn при early return

### Implementation

- [X] T006 [US3] In `static/js/chat-messages.js` `runRegenerate`: log `Перегенерация пропущена: …` on streaming/socket/preload/lock skip
- [X] T007 [US3] Extend `tests/test_edit_resend_regenerate.py` assert skip log strings present in source

**Checkpoint**: все US закрыты

---

## Phase 6: Polish

- [X] T008 Run `pytest -q tests/test_edit_resend_regenerate.py`; update `specs/013-edit-send-regenerate/spec.md` Status → Implemented; `specs/README.md` → implemented

---

## Dependencies

```text
T001 → T002–T007 → T008
T004 depends on T003
```

## Parallel Example

T002 и T006 — разные участки одного файла; на практике один воркер последовательно.
