# Tasks: Субагенты LLM с координатором

**Input**: Design documents from `/specs/007-llm-subagents/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/)

**Tests**: Обязательны (конституция VI + [quickstart.md](./quickstart.md)). Изоляция: временный SQLite, заголовки `[pytest]`.

**Organization**: По user stories spec.md. На этом хосте координатор implement — **1 воркер, максимум 2** если файлы не пересекаются.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Пакет и конфигурация без поведения хода

- [X] T001 Create package `app/services/agent/subagent/` with `__init__.py` exporting placeholders for runner, folding, roles
- [X] T002 Add settings `max_subagent_depth`, `max_concurrent_subagents`, `max_subagent_tool_rounds`, `max_subagent_result_chars`, `max_subagent_brief_chars`, `max_coordinator_tool_result_chars`, `subagent_timeout_sec`, `max_fetch_url_bytes`, `web_search_url` in `app/config.py` and matching names in `.env.example`
- [X] T003 [P] Add coordinator/subagent canon section to `docs/Sys-prompt.md` (delegate bulky work; fold results; no markdown images)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Модель, лимиты, роли, свёртка, tool schema — до историй

**⚠️ CRITICAL**: User stories не начинать, пока фаза не закрыта

- [X] T004 Add `SubagentRun` SQLAlchemy model and status/role enums in `app/db/models.py` per `data-model.md`
- [X] T005 Add Alembic revision `alembic/versions/b0c1d2e3f4a5_subagent_runs.py` (`down_revision` = current head `e8f9a0b1c2d3`) creating `subagent_runs`
- [X] T006 Add SQLite `CREATE TABLE subagent_runs` path in `app/db/migrate.py`
- [X] T007 Add `SubagentRunRepository` in `app/db/repositories.py` (create, update status, list by conversation+user message, list in_progress)
- [X] T008 Extend `TurnContext` in `app/services/turn_context.py` with `subagent_depth`, `subagent_run_id`, `subagent_slot`
- [X] T009 Implement `app/services/agent/subagent/limits.py` (depth reject, timeout, slot semaphore factory)
- [X] T010 Implement `app/services/agent/subagent/roles.py` (RoleProfile tool lists for image/document/web/general)
- [X] T011 Implement `app/services/agent/subagent/folding.py` (SubagentResult JSON, `MAX_SUBAGENT_RESULT_CHARS`, truncation flag)
- [X] T012 Implement `app/services/agent/subagent/prompts.py` (role system prompts; coordinator suffix text)
- [X] T013 Add `spawn_subagent` JSON schema to `app/integrations/tool_definitions.py` and append name to all `PRESET_TOOL_NAMES`
- [X] T014 Wire `TurnContext` depth=0 and shared `tool_state`/slot from `app/services/agent/orchestrator.py` without splitting the file for AUDIT

**Checkpoint**: Миграции применяются, schema tool видна пресетам, свёртка покрывается юнитом без LLM

---

## Phase 3: User Story 1 - Координатор делегирует задачу (Priority: P1) 🎯 MVP

**Goal**: `spawn_subagent` запускает изолированный ход; родитель получает только свёртку; простой вопрос без spawn

**Independent Test**: `pytest tests/test_subagent_runner.py tests/test_subagent_fold.py tests/test_spawn_subagent_tool.py` — мок LLM, без SD

### Tests

- [X] T015 [P] [US1] Tests for folding truncation and parent-history exclusion in `tests/test_subagent_fold.py`
- [X] T016 [P] [US1] Tests: coordinator spawn returns fold only; simple turn does not insert `subagent_runs` in `tests/test_spawn_subagent_tool.py`

### Implementation

- [X] T017 [US1] Implement `SubagentRunner` in `app/services/agent/subagent/runner.py` (fresh llm_messages, role prompt, own tool rounds, persist SubagentRun)
- [X] T018 [US1] Implement `handle_spawn_subagent` in `app/integrations/tools/handlers.py` and register in `app/integrations/tools/registry.py`
- [X] T019 [US1] Pass executor conversation, cancel_event, emit, tool_state, slot into runner from `app/integrations/tool_executor.py`
- [X] T020 [US1] Cap coordinator tool-result size via `folding.py` when storing tool messages in `app/services/agent/tool_call_handler.py`
- [X] T021 [US1] Append coordinator delegation instructions from `prompts.py` into preset system prompt path used by `app/services/agent/orchestrator.py` / `app/db/seed.py`
- [X] T022 [US1] Register `spawn_subagent` on MCP in `app/integrations/mcp_server.py` using the same in-process handler (no HTTP to self)

**Checkpoint**: MVP — делегирование + свёртка; простой вопрос без run

---

## Phase 4: User Story 2 - Генерация изображений через субагента (Priority: P1)

**Goal**: Роль `image` вызывает SD-tools; картинки в текущей беседе; свёртка без журнала прогресса

**Independent Test**: Мок `generate_image` → WS `image` + artifact в result; текст без `![](`

- [X] T023 [US2] Restrict image-role tools in `app/services/agent/subagent/roles.py` to parent preset SD subset (txt2img vs img2img)
- [X] T024 [US2] Bubble worker `emit_image` / image_urls to parent conversation in `app/services/agent/subagent/runner.py` and `app/integrations/tool_executor.py`
- [X] T025 [US2] Include image artifacts in fold JSON in `app/services/agent/subagent/folding.py`
- [X] T026 [US2] Tests for image-role artifacts and no markdown images in `tests/test_subagent_runner.py`
- [X] T027 [US2] Keep `_SD_TOOL_SEMAPHORE` shared so nested generate cannot bypass process limit (`app/services/agent/tool_call_handler.py`)

**Checkpoint**: Картинка в ленте, координатор видит URL в свёртке

---

## Phase 5: User Story 3 - Документы и большие данные (Priority: P1)

**Goal**: Роль `document` читает/ищет в своей беседе; координатор не получает сырой extract 50k

**Independent Test**: Длинный extract у worker → quotes+summary у родителя; чужая беседа — отказ

- [X] T028 [US3] Add `search_conversation_documents` schema in `app/integrations/tool_definitions.py` and handler wrapping `app/services/document_rag_service.py`
- [X] T029 [US3] Enforce same-conversation attachment access in document tools used by runner (`app/integrations/tool_executor.py` / handlers)
- [X] T030 [US3] Fold long extract_text inside worker so parent only sees summary/quotes in `app/services/agent/subagent/folding.py`
- [X] T031 [US3] Tests for document fold and cross-conversation reject in `tests/test_subagent_runner.py`

**Checkpoint**: Большой документ не раздувает контекст координатора

---

## Phase 6: User Story 4 - Суб-суб агенты (Priority: P2)

**Goal**: depth=2 разрешён; depth=3 rejected; отмена каскадом

**Independent Test**: `tests/test_subagent_depth.py`

- [X] T032 [US4] Allow `spawn_subagent` on `general` when depth < max in `app/services/agent/subagent/roles.py` and `limits.py`
- [X] T033 [US4] Persist `parent_run_id` / depth=2 in `SubagentRunner` (`app/services/agent/subagent/runner.py`)
- [X] T034 [US4] Tests: depth 2 success, depth 3 rejected, cancel_event sets children cancelled in `tests/test_subagent_depth.py`

**Checkpoint**: Дерево из двух уровней, третьего нет

---

## Phase 7: User Story 5 - Несколько независимых субагентов (Priority: P2)

**Goal**: Два spawn в одном раунде; слот ≤2; fail одного не затирает success другого

**Independent Test**: Два мок-run в `tests/test_spawn_subagent_tool.py`

- [X] T035 [US5] Use shared `subagent_slot` semaphore in `handle_spawn_subagent` (`app/integrations/tools/handlers.py`)
- [X] T036 [US5] Isolate result_json per run so one failure cannot overwrite sibling in `app/services/agent/subagent/runner.py`
- [X] T037 [US5] Tests for parallel spawn, slot wait/reject, partial success in `tests/test_spawn_subagent_tool.py`

**Checkpoint**: SC-007

---

## Phase 8: User Story 7 - Статус в UI и F5 (Priority: P2)

**Goal**: Компактный статус; F5 видит живые subagents; без пузырей worker

**Independent Test**: `tests/test_subagent_ws.py` + ручной пункт 10 quickstart

- [X] T038 [US7] Emit `subagent_start` / `subagent_progress` / `subagent_done` from runner via existing emit in `app/services/agent/subagent/runner.py`
- [X] T039 [US7] Add `subagents[]` to `progress` and `get_generation_state` in `app/services/generation_state.py` and `app/api/ws_events.py`
- [X] T040 [US7] Dispatch new WS types in `static/js/chat-ws.js`
- [X] T041 [US7] Render compact subagent status (role + title/stage) without worker bubbles in `static/js/chat.js` / `static/js/chat-messages.js`
- [X] T042 [US7] Store `active_subagents` on assistant draft `content_json` in `app/services/streaming_draft.py` for F5
- [X] T043 [US7] Tests for connected.subagents and event payloads in `tests/test_subagent_ws.py`

**Checkpoint**: SC-006, SC-008

---

## Phase 9: User Story 6 - Сеть через субагента (Priority: P3)

**Goal**: `fetch_url` с SSRF-фильтром; `web_search` только при `WEB_SEARCH_URL`

**Independent Test**: `tests/test_fetch_url_ssrf.py`

- [X] T044 [US6] Implement SSRF allow/deny in `app/services/agent/subagent/ssrf.py`
- [X] T045 [US6] Implement `fetch_url` handler (httpx, size cap, HTML→text) in `app/integrations/tools/handlers.py` and schema in `app/integrations/tool_definitions.py`
- [X] T046 [US6] Implement `web_search` handler that rejects when `web_search_url` empty in `app/integrations/tools/handlers.py`
- [X] T047 [US6] Assign fetch/web tools to roles in `app/services/agent/subagent/roles.py`
- [X] T048 [US6] Tests: loopback/private denied, mock public page folded, unconfigured search rejected in `tests/test_fetch_url_ssrf.py`

**Checkpoint**: US6, FR-013

---

## Phase 10: Polish & Cross-Cutting Concerns

**Purpose**: Реестр пресетов, HANDBOOK, приёмка

- [X] T049 Update `tests/test_preset_tools.py` for `spawn_subagent` in every preset list
- [X] T050 [P] Update `docs/HANDBOOK.md` agent/tools section after spec (координатор, свёртка, глубина 2)
- [X] T051 [P] Update `AGENTS.md` one-liner on in-process subagents (не MCP self-call)
- [X] T052 Register MCP `fetch_url` / `search_conversation_documents` / `web_search` in `app/integrations/mcp_server.py` or document tools module
- [X] T053 Run `ruff check` on touched `app/` and `tests/`
- [X] T054 Run `quickstart.md` pytest set; `./restart.sh` after code (не LLM/SD)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (1)** → **Foundational (2)** BLOCKS stories
- **US1 (3)** → MVP
- **US2 (4)** and **US3 (5)** after US1 (оба P1, последовательно на 1 воркере)
- **US4 (6)** after US1 (нужен runner)
- **US5 (7)** after US1
- **US7 (8)** after US1 (статус); лучше после US2 чтобы видеть image+status
- **US6 (9)** независим по файлам `ssrf.py` после foundational, но роль web нужна US1 roles
- **Polish (10)** после нужных историй

### User Story Dependencies

- **US1**: после Phase 2
- **US2–US3**: после US1
- **US4–US5**: после US1
- **US7**: после US1 (UI)
- **US6**: после T010/T013 (роли/schema)

### Parallel Opportunities (лимит хоста 1–2)

- T002 ∥ T003
- T015 ∥ T016 (после T011)
- T050 ∥ T051
- Не параллелить задачи на один файл (`orchestrator.py`, `handlers.py`, `runner.py`, `chat.js`)

### Parallel Example: после Phase 2

```text
Воркер A: T015 fold tests
Воркер B: T016 spawn tests
Затем один воркер: T017 runner → T018 handler
```

---

## Implementation Strategy

### MVP First (US1)

1. Phase 1 + 2
2. Phase 3 (US1)
3. STOP: pytest T015/T016/T017 — простой вопрос без run, spawn даёт свёртку
4. Затем US2 (картинки) — главный выигрыш контекста на стенде

### Incremental Delivery

1. Setup + Foundational
2. US1 MVP
3. US2 изображения
4. US3 документы
5. US4 вложенность
6. US5 параллель
7. US7 UI/F5
8. US6 сеть
9. Polish + quickstart + `./restart.sh`

### Cursor-координатор (исполнение на этом LXC)

Один координатор. Воркеры: **1**, второй только на `[P]` с разными файлами.

| Волна | Задачи | Воркер |
|-------|--------|--------|
| 0 | T001–T014 foundational | координатор в этом чате (узкие правки конфига/модели) |
| 1 | T015–T022 US1 | 1 generalPurpose |
| 2 | T023–T027 US2 | 1 |
| 3 | T028–T031 US3 | 1 |
| 4 | T032–T037 US4+US5 | 1 |
| 5 | T038–T043 US7 | 1 (JS+WS) |
| 6 | T044–T048 US6 | 1 |
| 7 | T049–T054 polish | координатор |

Стоп: `interrupt: true`, не стартовать следующего воркера, кратко какие T = `[X]`. Resume: явный диапазон T, известный долг, не запускать второго координатора.

`[X]` ставить только после проверки файлов и pytest, если задача про тест.

---

## Notes

- Коммиты только по просьбе пользователя
- Не рестартить LLM/SD
- Не читать `.env` целиком
- Не дробить `orchestrator.py` ради AUDIT
