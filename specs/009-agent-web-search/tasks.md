# Tasks: Встроенный веб-поиск для агента

**Input**: Design documents from `/specs/009-agent-web-search/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Включены (конституция VI + план владельца: mock ddgs, URL override, матрица доступа).

**Organization**: По user stories US1–US4 из spec.md.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Repository root `/root/web-chat`: `app/`, `tests/`, `docs/`, `.env.example`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Зависимость и конфиг-имена

- [X] T001 Add `ddgs` to `requirements.txt` and install into `.venv`
- [X] T002 [P] Add `web_search_max_results` (default 5) in `app/config.py` and document `WEB_SEARCH_URL` (empty=ddgs) + `WEB_SEARCH_MAX_RESULTS` in `.env.example`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Единый контракт `web_search_query` (ddgs + reject codes); без матрицы доступа пока

**⚠️ CRITICAL**: US phases зависят от этого

- [X] T003 Implement ddgs path + unified `{status,query,provider,results}` and reject codes in `app/services/agent/subagent/web_fetch.py` (`web_search_query`; `asyncio.to_thread`; remove `web_search_unconfigured` as default)
- [X] T004 Update `handle_web_search` error mapping (`provider_error` / `rate_limited` / `timeout`) in `app/integrations/tools/handlers.py`
- [X] T005 [P] Align MCP `web_search` docstring with ddgs+URL semantics in `app/integrations/mcp_server.py`
- [X] T006 [P] Update `web_search` tool description (no «only WEB_SEARCH_URL») in `app/integrations/tool_definitions.py`

**Checkpoint**: Foundation ready — provider works with empty URL via ddgs

---

## Phase 3: User Story 1 - Поиск без настройки внешнего URL (Priority: P1) 🎯 MVP

**Goal**: Пустой `WEB_SEARCH_URL` → ddgs → структурированные results

**Independent Test**: Mock ddgs; empty URL; `status=ok`, `provider=ddgs`; no `web_search_unconfigured`

### Tests for User Story 1

- [X] T007 [P] [US1] Add mock-ddgs success/empty-results tests in `tests/test_web_search.py`
- [X] T008 [P] [US1] Replace unconfigured-reject expectation in `tests/test_fetch_url_ssrf.py` with ddgs-path behavior

### Implementation for User Story 1

- [X] T009 [US1] Ensure empty-query reject and max_results clipping in `app/services/agent/subagent/web_fetch.py`
- [X] T010 [US1] Verify ToolExecutor path returns contract JSON via existing registration in `app/integrations/tools/handlers.py`

**Checkpoint**: US1 independently testable

---

## Phase 4: User Story 2 - Override через WEB_SEARCH_URL (Priority: P2)

**Goal**: Непустой URL → только HTTP override, `provider=url`, нормализация results

**Independent Test**: Mock httpx; ddgs not called; normalized results or single pseudo-result

### Tests for User Story 2

- [X] T011 [P] [US2] Add URL-override + no-ddgs-call tests in `tests/test_web_search.py`

### Implementation for User Story 2

- [X] T012 [US2] Normalize URL-override JSON/HTML into `results[{title,url,snippet}]` in `app/services/agent/subagent/web_fetch.py`
- [X] T013 [US2] Keep invalid scheme → `invalid_web_search_url`; no ddgs fallback on URL failure in `app/services/agent/subagent/web_fetch.py`

**Checkpoint**: US1 + US2 work

---

## Phase 5: User Story 3 - Кто видит web_search (Priority: P1)

**Goal**: `default` + роль `web` всегда; general/image/document — без прямого tool

**Independent Test**: Assert preset/role tool lists

### Tests for User Story 3

- [X] T014 [P] [US3] Assert `PRESET_TOOL_NAMES["default"]` contains `web_search` and image/document presets do not in `tests/test_preset_tools.py`
- [X] T015 [P] [US3] Assert `web_role_tools()` always includes `web_search`; `general` does not in `tests/test_fetch_url_ssrf.py` or `tests/test_web_search.py`

### Implementation for User Story 3

- [X] T016 [US3] Add `web_search` to `PRESET_TOOL_NAMES["default"]` in `app/integrations/tool_definitions.py`
- [X] T017 [US3] Make `web_role_tools()` always return `fetch_url` + `web_search` in `app/services/agent/subagent/roles.py`
- [X] T018 [P] [US3] Update coordinator + web role prompts in `app/services/agent/subagent/prompts.py` and sync `docs/Sys-prompt.md` (seed/migrate only if preset DB text requires it)

**Checkpoint**: Access matrix matches FR-005–FR-007

---

## Phase 6: User Story 4 - Честный отказ (Priority: P1)

**Goal**: Reject without invented results; map provider failures

**Independent Test**: empty_query / simulated provider_error / timeout payloads have no fake URLs

### Tests for User Story 4

- [X] T019 [P] [US4] Add reject-path tests (empty_query, provider_error, timeout) in `tests/test_web_search.py`

### Implementation for User Story 4

- [X] T020 [US4] Map ddgs/httpx failures to contract error codes without fabricating `results` in `app/services/agent/subagent/web_fetch.py` and `app/integrations/tools/handlers.py`

**Checkpoint**: Honest reject covers FR-004 / SC-002

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Docs, lint, restart, quickstart

- [X] T021 [P] Update HANDBOOK §9.6 (and AGENTS.md if needed) for ddgs default + URL override in `docs/HANDBOOK.md` / `AGENTS.md`
- [X] T022 Run `pytest -q tests/test_web_search.py tests/test_fetch_url_ssrf.py tests/test_preset_tools.py` and `ruff check` on touched paths
- [X] T023 Run `./restart.sh` (web-chat only) and `curl` `/api/health`; execute `specs/009-agent-web-search/quickstart.md` acceptance checklist
- [X] T024 Mark feature status Completed in `specs/009-agent-web-search/spec.md` and set `008`/`009` registry notes if needed in `specs/README.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: start immediately
- **Foundational (Phase 2)**: after Setup — BLOCKS stories
- **US1 (Phase 3)**: after Foundation — MVP
- **US2 (Phase 4)**: after Foundation (extends `web_search_query`)
- **US3 (Phase 5)**: after Foundation; prompts after tool lists
- **US4 (Phase 6)**: after Foundation; shares reject paths with US1/US2
- **Polish (Phase 7)**: after US1–US4

### User Story Dependencies

- **US1**: Foundation only
- **US2**: Foundation; shares `web_fetch.py` with US1 (sequential preferred on this host)
- **US3**: Foundation; independent of live search
- **US4**: Foundation; reject codes used by US1/US2

### Parallel Opportunities

- T002 || T001 after deciding install order (install needs requirements first → T001 then T002 [P] docs/config)
- T005 || T006 after T003/T004
- Test tasks marked [P] within a story
- On this LXC: max 1–2 parallel workers; prefer sequential

### Parallel Example: User Story 3

```bash
# After T016/T017:
Task: "Assert preset matrix in tests/test_preset_tools.py"
Task: "Assert web_role_tools always has web_search"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1–2 → ddgs path works
2. Phase 3 US1 → validate with mocks
3. Then US3 (access) so coordinator can see the tool
4. US2 override, US4 rejects, polish

### Suggested order on this host (sequential)

T001 → T002 → T003 → T004 → T005/T006 → T007–T010 → T016–T018 → T011–T013 → T019–T020 → T021–T024

---

## Notes

- Commits only if the human asks
- Do not restart LLM/SD
- `[X]` only after verifying files/tests
- Limit parallel Task agents ≤2
