---
description: "Исполняемый список задач 008-subagent-ui-visibility"
---

# Tasks: Видимость субагентов в ленте

**Input**: Design documents from `/specs/008-subagent-ui-visibility/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Обязательны (конституция VI + spec FR-017 + [quickstart.md](./quickstart.md)). Изоляция: временный SQLite, заголовки бесед `[pytest]`, без живого LLM/SD. Строгий red-green TDD **не** требуется.

**Organization**: По user stories spec.md. На этом хосте координатор implement — **1 воркер, максимум 2** если файлы не пересекаются.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: можно параллелить (разные файлы, нет зависимости на незакрытую задачу)
- **[USx]**: только фазы user story (Setup / Foundational / Polish — без метки)
- В описании — точный путь файла

## Path Conventions

Монолит: `app/`, `static/`, `tests/`, `docs/` от корня `/root/web-chat`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Хелпер снимка/сверки живёт в существующем пакете; новый микросервис и Alembic не заводим

- [X] T001 Create `app/services/agent/subagent/snapshot.py` as home for snapshot/reconcile helpers (keys `subagents` / `active_subagents`, live vs terminal status sets per `specs/008-subagent-ui-visibility/data-model.md`); export from `app/services/agent/subagent/__init__.py` without changing spawn; no new microservice, no Alembic, do not split `app/services/agent/orchestrator.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Общий хелпер сверки, публичный элемент снимка, пакетный list учёта, точка persist в черновике — до любой user story

**⚠️ CRITICAL**: User stories не начинать, пока фаза не закрыта. Новой таблицы нет.

- [X] T002 [P] Extend `public_subagent_item` in `app/services/agent/subagent/status.py` with optional `summary` and `detail`; live statuses `queued`|`running`; history fields `id`/`role`/`status`/`title`/`summary`/`depth` per `data-model.md`; never copy `task`, `brief`, or `trace_json`
- [X] T003 Implement `reconcile_subagents_snapshot(cache, runs)` in `app/services/agent/subagent/snapshot.py` per `data-model.md` FR-009 (no runs → empty; runs + empty cache → from DB; `status` always from runs; drop snapshot-only ids; `title`/`summary` from cache if non-empty else runs / `title_for_role`)
- [X] T004 [P] Add `SubagentRunRepository.list_by_conversation` in `app/db/repositories.py` (batch by `conversation_id`, order `created_at`; no N+1)
- [X] T005 On `subagent_done` in `AssistantStreamDraft.apply_subagent_event` (`app/services/streaming_draft.py`): remove that `id` from `active_subagents` and append/update the terminal item in `content_json.subagents` via `public_subagent_item` (`status`/`summary` from payload); keep F5 live semantics for remaining `active_subagents`; do not write arrays from model `content_text`

**Checkpoint**: Хелпер сверки и форма снимка готовы; done не теряет факт запуска; F5 `active_subagents` не сломан

---

## Phase 3: User Story 1 - Live-индикатор в пузыре текущего ответа (Priority: P1) 🎯 MVP

**Goal**: Явный live-бейдж (роль, title/stage, «идёт») внутри пузыря текущего ответа; кадры WS 007 те же; без пузырей исполнителя

**Independent Test**: Ход с реальным субагентом — в пузыре текущего ответа за несколько секунд виден явный индикатор (роль и «идёт»); отдельных пузырей исполнителя нет. `pytest tests/test_subagent_ws.py` зелёный (F5 `active_subagents`)

### Tests

- [X] T006 [US1] Update `tests/test_subagent_ws.py`: F5 `active_subagents` / `connected.subagents` stay green; after `subagent_done` that `id` is gone from `active_subagents` (may appear in `subagents`); tmp SQLite, titles `[pytest]`, no live LLM/SD

### Implementation

- [X] T007 [P] [US1] In `static/css/chat-messages.css` make `.message-subagent` live badge more visible than muted-only (contrast, `[data-status]` / status class, «идёт» for `queued`/`running`); do **not** add user/waiting `margin-top` here (US4); do not change `.chat-messages` gap; do not override `.has-live-preview` width
- [X] T008 [P] [US1] In `static/js/chat-messages.js` update `formatSubagentLine` / `renderSubagentStatus`: role, title or stage/detail, explicit «идёт» for `queued`/`running`; set `li.dataset.status`; several runs = separate `<li>`; empty list → `hidden` (FR-016)
- [X] T009 [US1] In `static/js/chat.js`: `onSubagentDone` keep the item with terminal status (do not `delete` so the indicator stops looking like «идёт» while the turn is open); on F5/`connected` merge draft `content_json.subagents` with live `active_subagents` into the same `.message-subagents`; no new WS types (`contracts/live-badge.md`); no worker bubbles; do not edit `static/js/chat-ws.js` unless dispatch already exists

**Checkpoint**: MVP live — заметный индикатор; WS 007 не менялся; регресс F5 зелёный

---

## Phase 4: User Story 2 - Постоянная метка в истории сообщения (Priority: P1)

**Goal**: Терминальные запуски пишутся в `content_json.subagents` на done/finalize; `load()` истории рисует метку; без реального run метки нет

**Independent Test**: Завершить ход с run — после F5/повторного открытия метка на assistant. Ход без spawn — метки нет, даже если текст модели утверждает обратное. `pytest tests/test_subagent_ui_persist.py`

### Tests

- [X] T010 [US2] Add `tests/test_subagent_ui_persist.py`: after done+finalize, `content_json.subagents` has a real `id` (= `subagent_runs.id`, no `run_id` key) and `active_subagents` is `[]`; no `subagent_runs` insert → key missing or `[]`; `failed`/`cancelled`/`rejected` not stored as `succeeded`; tmp SQLite, titles `[pytest]`, mocks, no live LLM/SD

### Implementation

- [X] T011 [US2] Preserve `content_json.subagents` in `enter_tool_round` / `_ensure_message` patches in `app/services/streaming_draft.py`; add a draft helper that returns the terminal snapshot and clears `active_subagents` for finalize
- [X] T012 [US2] In `persist_assistant_message` (`app/services/agent/message_persister.py`) merge draft `subagents` into the final `content_json`, set `active_subagents=[]`, backfill from `SubagentRunRepository` for this turn's `source_user_message_id` if the cache is incomplete; optional `source_user_message_id` kwarg only — `app/services/agent/orchestrator.py` may pass `user_message.id`, do not split the orchestrator; keys per `data-model.md`
- [X] T013 [US2] In `static/js/chat-messages.js` `rowFromDb` / `buildAssistantRow`: render the history badge from `content_json.subagents` via `renderSubagentStatus` (pass `m.content_json`); not from `content_text`; empty/missing → no frame (FR-016); depth=2 in the same list, no worker bubbles

**Checkpoint**: Снимок переживает сохранение хода; метка видна при load истории

---

## Phase 5: User Story 3 - Источник истины: снимок и учёт запусков (Priority: P1)

**Goal**: GET `/messages` обогащает и сверяет `content_json.subagents` с `subagent_runs` (канон БД); ложного успеха нет; `MessageOut` без нового top-level поля

**Independent Test**: Фикстура runs+messages (без живого persist-пути): учёта нет + снимок `succeeded` → метки нет; учёт есть + снимок пуст → метка из БД; учёт `failed`/`cancelled` + снимок `succeeded` → статус учёта. `pytest tests/test_subagent_history.py`

### Tests

- [X] T014 [US3] Add `tests/test_subagent_history.py`: GET `/api/conversations/{id}/messages` FR-009 three cases + contract payload (`id`, `role`, `status` enum, no `trace_json`) per `contracts/history-subagent-badge.json` and `contracts/history-subagents.md`; fixture inserts `SubagentRun` + messages independently of the persist path; tmp SQLite, titles `[pytest]`, no live LLM/SD

### Implementation

- [X] T015 [US3] Implement history enrich using `reconcile_subagents_snapshot` from `app/services/agent/subagent/snapshot.py` plus grouping in `app/db/repositories.py`: runs by `source_user_message_id`, map to the first `role=assistant` after that user (skip coordinator tool messages) per `data-model.md`; one `list_by_conversation` per history fetch
- [X] T016 [US3] Thin call after media enrich in `app/api/messages.py` `list_messages`; apply to DTO only, no write-back of the reconcile into `messages`; `MessageOut` in `app/api/schemas.py` stays without a new top-level field
- [X] T017 [P] [US3] Ensure `history_to_llm_messages` in `app/services/message_builder.py` does not send `subagents` / `active_subagents` as LLM content (UI cache only; no base64)

**Checkpoint**: FR-008/FR-009: канон — БД; кэш не врёт успехом

---

## Phase 6: User Story 4 - Верхний отступ у пузыря пользователя и waiting-пузыря (Priority: P2)

**Goal**: `margin-top`/`padding-top` у `.chat-message.user` и waiting-пузыря на токенах `--space-2`/`--space-3`; gap ленты и ширина waiting/превью без регресса

**Independent Test**: Светлая и тёмная тема — зазор сверху у user и waiting; waiting остаётся `width: fit-content`; `.has-live-preview` той же ширины. `pytest tests/test_subagent_ui_css.py`

### Tests

- [X] T018 [US4] Add `tests/test_subagent_ui_css.py` (read CSS, no Selenium): `static/css/chat-messages.css` waiting selector still `width: fit-content`; `.has-live-preview` still uses `--assistant-bubble-width`; user/waiting `margin-top` uses `--space-2` or `--space-3`; the same `margin-top` rules exist under `body.dark-theme`; `static/css/chat-layout.css` `.chat-messages { gap }` unchanged

### Implementation

- [X] T019 [US4] Add `margin-top` (and `padding-top` if needed) on `.chat-message.user`, `.chat-message.assistant.streaming.waiting.is-busy`, and `.chat-message.assistant.streaming.is-busy:not(.has-content):not(.has-images):not(.has-reasoning)` in `static/css/chat-messages.css` using `--space-2`/`--space-3`; same selectors for `body.dark-theme`; do not change `.chat-messages` gap; do not override `.has-live-preview` width/padding

**Checkpoint**: FR-013–015, SC-005

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: HANDBOOK, линтер, приёмка quickstart; только `./restart.sh` web-chat

- [X] T020 [P] Update `docs/HANDBOOK.md` §9.6: live badge more visible in the current assistant bubble; permanent history mark from `content_json.subagents` after GET enrich; compactness 007 FR-014; link `specs/008-subagent-ui-visibility/`
- [X] T021 Run `ruff check` on touched `app/` and `tests/`
- [X] T022 Run [quickstart.md](./quickstart.md) pytest set (`tests/test_subagent_history.py tests/test_subagent_ui_persist.py tests/test_subagent_ws.py tests/test_subagent_ui_css.py`); then `./restart.sh` (web-chat only, not LLM/SD)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (1)** → **Foundational (2)** BLOCKS stories
- **US1 (3)** after Phase 2 — live CSS/JS; 🎯 MVP
- **US2 (4)** after T005 (persist-точка) и после T008 (тот же `chat-messages.js` для history render)
- **US3 (5)** логически использует форму снимка US2, но **тестируется независимо** фикстурой runs+messages; код enrich после T003+T004
- **US4 (6)** независим от persist; тот же `chat-messages.css`, что US1 T007 → **не** `[P]` с T007
- **Polish (7)** после нужных историй

### User Story Dependencies

- **US1**: после Phase 2; не зависит от persist истории
- **US2 persist**: после T005; UI load-рендер после T008
- **US3 enrich**: после T003+T004; независимо тестируется без US2 persist
- **US4**: после T007 (один CSS-файл)

### Within Each User Story

- Тесты в фазе US обязательны; строгий «FAIL before implementation» не гейтить
- Хелпер/модель до API
- Не две `[P]`-задачи на один файл

### Parallel Opportunities (лимит хоста 1–2)

- T002 ∥ T004
- T007 ∥ T008 (CSS vs `chat-messages.js`)
- T015 ∥ T017 (после T014; `repositories.py` vs `message_builder.py`)
- После T005: воркер A = US1 (JS/CSS), воркер B = US3 (API enrich) — разные файлы
- **Не** параллелить: T007 и T019 (`chat-messages.css`); T008 и T013 (`chat-messages.js`); T005 и T011 (`streaming_draft.py`); две задачи в `repositories.py` (T004 затем T015)

### Parallel Example: после Phase 2

```text
Воркер A: T006 WS regression → T007 CSS live ∥ T008 render → T009 chat.js
Воркер B (только если файлы не пересекаются): T014 enrich tests → T015+T016+T017
Затем один воркер: US2 persist (T010–T013) → US4 CSS (T018–T019)
```

---

## Implementation Strategy

### MVP First (US1)

1. Phase 1 + 2
2. Phase 3 (US1 live)
3. **STOP and VALIDATE**: `pytest tests/test_subagent_ws.py`; визуально явный «идёт»
4. Затем US2 persist + US3 enrich (оба P1 для метки в истории)

### Incremental Delivery

1. Setup + Foundational
2. US1 live 🎯
3. US2 снимок + рендер истории
4. US3 сверка GET
5. US4 CSS-зазор
6. Polish + quickstart + `./restart.sh`

### Cursor-координатор (исполнение на этом LXC)

Один координатор. Воркеры: **1**, второй только на `[P]` с разными файлами.

| Волна | Задачи | Воркер |
|-------|--------|--------|
| 0 | T001–T005 setup+foundational | 1 (T002 ∥ T004) |
| 1 | T006–T009 US1 | 1 (T007 ∥ T008) |
| 2 | T010–T013 US2 | 1 |
| 3 | T014–T017 US3 | 1 (T015 ∥ T017) |
| 4 | T018–T019 US4 | 1 |
| 5 | T020–T022 polish | координатор |

Стоп: `interrupt: true`, не стартовать следующего воркера, кратко какие T = `[X]`. Resume: явный диапазон T, известный долг, не запускать второго координатора.

`[X]` ставить только после проверки файлов (и pytest, если задача про тест).

---

## Phase 8: Convergence

**Purpose**: Закрыть зазор FR-012 на клиенте — метка после `done` не исчезает до F5; summary доступен в раскрытии без `trace_json`

- [X] T023 [US2] In `static/js/chat.js` `_settleStreamElement`: keep `.message-status` visible when `.message-subagents` has items; hide progress pill/preview only; in `_syncFinalAssistantText` call `WebChatMessages.attachHistorySubagentBadge` from reconciled `content_json.subagents` (FR-003/FR-012)
- [X] T024 [P] [US2] In `static/js/chat-messages.js` render terminal items with non-empty `summary` as `<details class="message-subagent-details">` (collapsed line = role/title/status; body = summary); `attachHistorySubagentBadge` unhides status and hides pill; no worker bubbles / no `trace_json` (007 FR-014)
- [X] T025 [P] [US2] In `static/css/chat-messages.css` style `.message-subagent-details` / `.message-subagent-body` and `.message-status-pill.hidden`; do not change waiting width or `.chat-messages` gap
- [X] T026 Add `tests/test_subagent_ui_badge_persist.py`: static contract that settle preserves subagents, sync calls `attachHistorySubagentBadge`, and details/summary markup exists without `trace_json`
- [X] T027 Run quickstart pytest set + `tests/test_subagent_ui_badge_persist.py`; `./restart.sh` (web-chat only)

---

## Notes

- Тесты обязательны, строгий TDD нет
- Коммиты только по просьбе пользователя
- Не рестартить LLM/SD
- Не читать `.env` целиком
- Не дробить `orchestrator.py` ради AUDIT
- Не править `specs/007-llm-subagents/` (кроме ссылок)
- WS-кадры 007 не менять (`contracts/live-badge.md`)
- `MessageOut` без нового top-level поля
- Git-ветки не создавать
