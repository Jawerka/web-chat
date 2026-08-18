---
description: "Исполняемый список задач 011-stream-ui-stability"
---

# Tasks: Стабильный пузырь стрима и автоскрытие info-баннера

**Input**: Design documents from `/specs/011-stream-ui-stability/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Обязательны (конституция VI). Чтение CSS/JS файлов, без Selenium, без живого LLM/SD.

**Organization**: По user stories spec.md. На этом хосте координатор implement — **1 воркер**.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: можно параллелить
- **[USx]**: фаза user story
- В описании — точный путь файла

## Path Conventions

Монолит: `static/`, `tests/` от корня `/root/web-chat`.

---

## Phase 1: Setup

**Purpose**: Контрактный тест-файл; новая инфраструктура не нужна

- [X] T001 Add `tests/test_stream_ui_stability.py` (CSS/JS file-contract helpers; no Selenium)

---

## Phase 2: Foundational

Нет блокирующих задач: схема БД, auth, роутеры не меняются.

**Checkpoint**: Можно сразу US1

---

## Phase 3: User Story 1 - Пузырь не дёргается (Priority: P1) 🎯 MVP

**Goal**: Нет waiting-рецидива на широком busy; стабильный margin-top; без transition ширины/паддинга; скролл reasoning только при росте высоты

**Independent Test**: `pytest tests/test_stream_ui_stability.py` + ручной ход с reasoning (quickstart)

### Tests

- [X] T002 [US1] In `tests/test_stream_ui_stability.py` assert CSS: wide busy (`has-reasoning`/`has-content`/`has-images`) has `margin-top: var(--space-2)` and does not transition `width`/`max-width`/`padding`; narrow waiting still `width: fit-content`

### Implementation

- [X] T003 [US1] In `static/js/chat.js` `showProgress` and `_renderSubagentStatus`: add `waiting` only if stream bubble has none of `has-reasoning`/`has-content`/`has-images`; always keep `is-busy` while progress is shown
- [X] T004 [P] [US1] In `static/css/chat-messages.css` add wide-busy rules: `margin-top: var(--space-2)` (light + `body.dark-theme`); override `transition` so width/max-width/padding are not animated; do not change narrow waiting `fit-content` or `.has-live-preview` width
- [X] T005 [US1] In `static/js/chat/streaming-controller.js` `onReasoningDelta`: call `_scheduleScrollToBottom` only if assistant bubble `offsetHeight` changed

**Checkpoint**: US1 — пузырь не прыгает; 008 waiting-pill не сломан

---

## Phase 4: User Story 2 - Info-баннер сам исчезает (Priority: P1)

**Goal**: `showInfo` ~4 с; leftover hide после автопрогрева; нет рестарта анимации на тот же текст

**Independent Test**: контракт JS в том же pytest + ручной прогрев SD (quickstart)

### Tests

- [X] T006 [US2] In `tests/test_stream_ui_stability.py` assert `showInfo` default autoHide > 0; `ensureBeforeSend` hides leftover `is-info` in `finally`; same-text visible info does not toggle `hidden`

### Implementation

- [X] T007 [US2] In `static/js/chat.js` `showInfo`: default `autoHideMs = 4000`; if banner already `is-info`, not `hidden`, and text unchanged — skip class churn (do not remove/add `hidden`)
- [X] T008 [US2] In `static/js/chat-preload-models.js` `ensureBeforeSend` `finally`: call `hideError` only while banner has `is-info` (do not clear error/success)

**Checkpoint**: US1+US2

---

## Phase 5: Polish

- [X] T009 [P] Run `pytest -q tests/test_stream_ui_stability.py tests/test_subagent_ui_css.py`
- [X] T010 `./restart.sh` (не LLM/SD)

---

## Dependencies

- T001 → T002/T006 (можно писать тесты сразу, затем код)
- T003 и T004 независимы по файлам; T005 после T003 логически
- T007/T008 после T006
- T009 после кода; T010 после зелёных тестов
- T011–T015 после US1+US2 (доработка приёмки US3)
- T016–T020 после US3 (рецидив `waiting` при живом `.message-reasoning`)

---

## Phase 6: User Story 3 - Пузырь своей реплики не прыгает (Priority: P1)

**Goal**: Постоянный `margin-top` у `.chat-message.assistant`; progress-скролл только при росте высоты; `margin-top` user без изменений

**Independent Test**: `pytest tests/test_stream_ui_stability.py tests/test_subagent_ui_css.py` + ручной ход (оба пузыря, 10 с)

### Tests

- [X] T011 [US3] In `tests/test_stream_ui_stability.py` assert `.chat-message.assistant` (light + `body.dark-theme`) has `margin-top: var(--space-2)` without requiring `waiting`/`is-busy`; `showProgress`/`onProgress` scroll only if stream bubble `offsetHeight` changed

### Implementation

- [X] T012 [P] [US3] In `static/css/chat-messages.css` set `margin-top: var(--space-2)` on `.chat-message.assistant` (light + `body.dark-theme`); do not change `.chat-message.user` margin, `.chat-messages` gap, waiting `fit-content`, or `.has-live-preview` width
- [X] T013 [US3] In `static/js/chat.js` `showProgress` / `onProgress`: call `_scheduleScrollToBottom` only if `streamEl.offsetHeight` changed (same idea as `onReasoningDelta`)

**Checkpoint**: US3 — зазор user–assistant стабилен во время хода и после settle

---

## Phase 7: Polish US3

- [X] T014 [P] Run `pytest -q tests/test_stream_ui_stability.py tests/test_subagent_ui_css.py`
- [X] T015 `./restart.sh` (не LLM/SD)

---

## Phase 8: Convergence — рецидив waiting при живых размышлениях

**Goal**: `waiting` не вешается, пока в DOM есть `.message-reasoning` (или текст/картинки); узкий pill не срабатывает на живом блоке размышлений; тот же снимок progress не трогает classList

**Independent Test**: `pytest tests/test_stream_ui_stability.py tests/test_subagent_ui_css.py` + DevTools: нет `waiting` рядом с `has-reasoning`

### Tests

- [X] T016 [US1] In `tests/test_stream_ui_stability.py` assert `_streamBubbleHasBody` reads `.message-reasoning` (and bubble/images); narrow pill selector includes `:not(:has(.message-reasoning))`; `add('waiting')` only in the no-body branch of `_syncBusyWaitingClasses`

### Implementation

- [X] T017 [US1] In `static/js/chat.js` `_streamBubbleHasBody`: true if DOM has `.message-reasoning`, non-empty `.message-bubble`, or children in `.message-images` (keep `has-*` classes as extra signal); `showProgress`: if label/detail/stage/percent unchanged, do not touch classList
- [X] T018 [P] [US1] In `static/css/chat-messages.css` add `:not(:has(.message-reasoning))` to the narrow pill `:not(.has-reasoning)` selectors; wide busy also matches `:has(.message-reasoning)` and does not depend on `waiting`; do not introduce `has-reasoning-wait`
- [X] T019 [P] Run `pytest -q tests/test_stream_ui_stability.py tests/test_subagent_ui_css.py`
- [X] T020 `./restart.sh` (не LLM/SD)
