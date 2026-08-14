# Tasks: Явный web search и grounding ответа

**Input**: Design documents from `/specs/010-web-search-grounding/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Включены (SC и plan требуют pytest coverage).

**Organization**: По user stories US1–US4; foundation блокирует все stories.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: parallelizable (разные файлы)
- **[Story]**: US1…US4
- Пути — относительно `/root/web-chat`

---

## Phase 1: Setup

**Purpose**: Константы и указатели без смены поведения

- [X] T001 Add `WEB_SEARCH_SNIPPET_MAX_CHARS = 400` (or settings field) in `app/services/agent/subagent/web_fetch.py` or `app/config.py`
- [X] T002 [P] Confirm contracts present under `specs/010-web-search-grounding/contracts/` (`web-search-result.json`, `web-sources.json`, `web-sources.md`)

---

## Phase 2: Foundational

**Purpose**: Нормализация hits + TurnContext поле — база для US1–US4

**⚠️ CRITICAL**: Stories не начинать до завершения фазы

- [X] T003 Implement URL dedupe + snippet clip + assign `id` 1…N + build `results_text` in `app/services/agent/subagent/web_fetch.py`
- [X] T004 [P] Add `web_sources: list[dict] | None = None` on `TurnContext` in `app/services/turn_context.py`
- [X] T005 [P] Add helper to merge web source dicts (dedupe by url) in `app/services/agent/subagent/folding.py` or small util next to turn context

**Checkpoint**: ok `web_search` payload has numbered hits + `results_text`; TurnContext готов к сбору

---

## Phase 3: User Story 1 — Нумерованная выдача и цитирование (P1) 🎯 MVP

**Goal**: LLM видит `[n]` и cite-or-abstain в промптах/описании tool

**Independent Test**: mock search → `id`/`results_text`; Sys-prompt + tool desc содержат cite-or-abstain

### Tests

- [X] T006 [P] [US1] Extend `tests/test_web_search.py` for `id` 1…N, `results_text`, snippet ≤400, URL dedupe

### Implementation

- [X] T007 [US1] Ensure handlers pass through new fields unchanged in `app/integrations/tools/handlers.py`
- [X] T008 [P] [US1] Update `web_search` tool description (cite `[n]`; fetch only hit URLs / spawn web) in `app/integrations/tool_definitions.py`
- [X] T009 [P] [US1] Add cite-or-abstain + today date line in `app/services/agent/subagent/prompts.py`
- [X] T010 [US1] Sync cite-or-abstain into `docs/Sys-prompt.md` and `app/db/seed.py` / `app/db/migrate.py` as required by constitution

**Checkpoint**: US1 — numbered payload + prompts

---

## Phase 4: User Story 2 — Источники из сети в сообщении (P1)

**Goal**: Persist `web_sources` + live labels + UI блок

**Independent Test**: persist from tool results only; UI helper builds «Источники из сети»; live label ≠ generic

### Tests

- [X] T011 [P] [US2] Add `tests/test_web_sources_persist.py` — sources from search/fetch; model-text URLs excluded

### Implementation

- [X] T012 [US2] Collect web_sources from `web_search`/`fetch_url` (and fold payload) into TurnContext in `app/services/agent/tool_call_handler.py`
- [X] T013 [US2] Persist `content_json.web_sources` in `app/services/agent/message_persister.py` (wire from orchestrator like `rag_sources`)
- [X] T014 [US2] Set `tool_done.summary` for web_search to `query · N результатов` in `app/integrations/tools/handlers.py` and/or `tool_call_handler.py`
- [X] T015 [P] [US2] Add Russian labels for web_search/fetch_url in `static/js/chat-labels.js` and `app/services/user_progress.py`
- [X] T016 [P] [US2] Implement `buildMessageWebSources` in `static/js/chat-message-blocks.js` + CSS mirror of RAG
- [X] T017 [US2] Render/attach web sources in `static/js/chat-messages.js` and `static/js/chat.js` (history + after-turn)

**Checkpoint**: US2 — persist + UI

---

## Phase 5: User Story 3 — Fold поиска субагента web (P1)

**Goal**: `web_search.results` не теряются при fold

**Independent Test**: mock subagent with hits → quotes + artifacts url + sources

### Tests

- [X] T018 [P] [US3] Add/extend fold ingest tests in `tests/test_subagent_fold_web.py` (or existing subagent fold test module)

### Implementation

- [X] T019 [US3] Ingest `web_search` results into quotes/artifacts/sources in `app/services/agent/subagent/runner.py`
- [X] T020 [US3] Add `quotes_from_web_search_payload` (or equivalent) in `app/services/agent/subagent/folding.py`
- [X] T021 [US3] Ensure parent turn merges folded web sources into `web_sources` via `tool_call_handler.py` / TurnContext

**Checkpoint**: US3 — fold сохраняет hits

---

## Phase 6: User Story 4 — Лимиты сниппета и anti-loop (P2)

**Goal**: snippet cap уже в foundation; anti-loop count для web tools

**Independent Test**: 4-й web_search/fetch_url в ходе → ToolAntiLoopExceeded

### Tests

- [X] T022 [P] [US4] Extend `tests/test_conversation_tool_state.py` (or new) for max_same on `web_search`/`fetch_url`

### Implementation

- [X] T023 [US4] Add `WEB_TOOL_NAMES` and count limit beside SD tools in `app/services/conversation_tool_state.py`

**Checkpoint**: US4 — anti-loop web

---

## Phase 7: Polish

**Purpose**: Docs, matrix regression, verify

- [X] T024 [P] Update HANDBOOK §9.6 for grounding/web_sources/UI in `docs/HANDBOOK.md`
- [X] T025 [P] Assert tool matrix unchanged (`default` has web_search, no fetch_url) in `tests/test_preset_tools.py`
- [X] T026 Run pytest for touched tests + `ruff check` on touched Python paths
- [X] T027 `./restart.sh` (web-chat only) and run `quickstart.md` acceptance checklist

---

## Dependencies & Execution Order

### Phase Dependencies

- Setup → Foundational → US1 → US2 / US3 (US3 может после T003; UI US2 параллельно backend) → US4 → Polish
- US2 зависит от T004/T005 (TurnContext)
- US3 зависит от T003 (формат hits) и стыкуется с T012/T021
- US4 независим после Setup, но логично после foundation

### User Story Dependencies

- **US1**: после Foundational
- **US2**: после Foundational (+ удобно после US1 prompts, но не обязательно)
- **US3**: после Foundational; merge sources с US2
- **US4**: после Setup; snippet уже в T003

### Parallel Opportunities (хост ≤2)

- T006∥T008∥T009; T015∥T016; T018∥T022; T024∥T025
- Implement: backend (T012–T014, T019–T021) ∥ UI (T015–T017) — макс. 1 helper

### MVP

Phases 1–3 (нумерация + cite-or-abstain). Полный продукт — все phases до T027.

---

## Notes

- Коммиты только по просьбе человека
- `[X]` только после проверки файлов/тестов
- Не рестартовать LLM/SD
