---
description: "Исполняемый список задач 014-regen-done-images"
---

# Tasks: Картинки после перегенерации без F5

**Input**: Design documents from `/specs/014-regen-done-images/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Обязательны (FR-007). Контракт JS, без Selenium/LLM/SD.

**Organization**: По user stories spec.md. Один воркер на хосте.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: можно параллелить
- **[USx]**: фаза user story
- В описании — точный путь файла

## Path Conventions

Монолит: `static/`, `tests/` от корня `/root/web-chat`.

---

## Phase 1: Setup

- [X] T001 Add `tests/test_regen_done_images.py` (fast-path без `!hadRegenerate`; onAck regenerate clears awaitingAck; `expectUserAck: false` в runRegenerate; `_completeGenerationUi` принимает `assistantMessageId` / `endStream`; retry в `_syncAssistantImagesToDom`)

---

## Phase 2: Foundational

Нет блокирующих задач (схема БД, сервер не меняются).

---

## Phase 3: User Story 1 - Картинки видны сразу после regenerate (Priority: P1) 🎯 MVP

**Goal**: Fast-path finalize + bind id из `done` + retry sync + один `endStreaming`

**Independent Test**: pytest контракт + ручной quickstart § regen img2img

### Implementation

- [X] T002 [US1] In `static/js/chat.js` `onTurnDone`: remove `!hadRegenerate` so regenerate uses the same live-stream fast-path
- [X] T003 [US1] In `static/js/chat.js` `_completeGenerationUi`: accept `assistantMessageId` and `endStream`; bind id via `_ensureStreamBoundToMessageId` before reload; `loadMessages({ force: true })` when id known and no live stream; skip `endStreaming` when `endStream: false`
- [X] T004 [US1] In `static/js/chat.js` `onTurnDone`: pass `{ assistantMessageId, endStream: false }` into `_completeGenerationUi`; keep single `endStreaming` in `afterReload`
- [X] T005 [US1] In `static/js/chat.js` `_syncAssistantImagesToDom`: retry 1–2× (~150–250 ms) when image URLs empty; call with retries from `afterReload`

**Checkpoint**: regenerate done финализирует пузырь по id из `done`

---

## Phase 4: User Story 2 - Тот же исход для Edit+Send (Priority: P1)

**Goal**: Edit+Send использует тот же путь завершения, что кнопка

**Independent Test**: отдельного кода нет; контракт US1 покрывает `onTurnDone` независимо от входа; 013-тесты зелёные

### Implementation

- [X] T006 [US2] Confirm `static/js/chat.js` `_submitEdit` still calls `_runRegenerate` (013); no second finalize path. Run `pytest -q tests/test_edit_resend_regenerate.py`

**Checkpoint**: US1+US2

---

## Phase 5: User Story 3 - regenerate ≠ unacked send (Priority: P2)

**Goal**: не ставить `_awaitingGenerationAck` на regenerate; ack его сбрасывает

**Independent Test**: pytest: `expectUserAck: false` в runRegenerate; onAck при `_regenerating` clears flag

### Implementation

- [X] T007 [US3] In `static/js/chat/streaming-controller.js` `startStreaming(app, { expectUserAck = true } = {})`; set `_awaitingGenerationAck` only when true
- [X] T008 [US3] In `static/js/chat.js` `startStreaming(opts)`: pass opts through; `onAck`: if `_regenerating` then `_awaitingGenerationAck = false; return;`
- [X] T009 [US3] In `static/js/chat-messages.js` `runRegenerate`: `app.startStreaming({ expectUserAck: false })`

**Checkpoint**: все US закрыты

---

## Phase 6: Polish

- [X] T010 Run `pytest -q tests/test_regen_done_images.py tests/test_edit_resend_regenerate.py`; `./restart.sh`; update `specs/014-regen-done-images/spec.md` Status → Implemented; `specs/README.md` → implemented

---

## Dependencies

```text
T001 → T002–T005 → T006 → T007–T009 → T010
T004 depends on T003
T008 depends on T007
T009 depends on T007
```

## Parallel Example

T007 (streaming-controller.js) и T002 (chat.js onTurnDone) — разные файлы; на практике один воркер последовательно.

## MVP

T001–T005 (US1). Без US3 live-grid уже должна остаться после done; US3 убирает усилитель temp-строк.
