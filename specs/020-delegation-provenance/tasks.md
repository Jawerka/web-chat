# Tasks: Доказательства вложенной делегации

**Input**: Design documents in `/specs/020-delegation-provenance/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, quickstart.md

## Phase 1: User Story 1 — Сохранить источники через вложенные поручения (Priority: P1)

**Goal**: artifacts, citations and images are transferred through nested folds without duplication or provenance loss.

**Independent Test**: synthetic general → web/document → coordinator chain preserves all evidence through two folds; rerun is idempotent and legacy data remains readable.

- [X] T001 [P] [US1] Add regression cases for nested artifacts, citations, images, duplicate provenance and legacy fold payloads in `tests/test_subagent_fold.py` and `tests/test_subagent_fold_web.py` (roadmap T025).
- [X] T002 [US1] Normalize and merge child `artifacts`, `quotes`, `citations` and provenance in `app/services/agent/subagent/folding.py` and `app/services/agent/subagent/runner.py` (roadmap T025).

## Phase 2: User Story 2 — Однозначно связать цитату с источником (Priority: P1)

**Goal**: each quote keeps a stable identity to its URL or attachment and fragment across repeated folds.

**Independent Test**: two branches with colliding local source numbers retain distinct stable source IDs; legacy results with only quote strings still load.

- [X] T003 [P] [US2] Add citation identity and two-level web/document fold regressions in `tests/test_subagent_fold_web.py` (roadmap T026).
- [X] T004 [US2] Add backward-compatible citation normalization with stable `source_id`, source title and fragment in `app/services/agent/subagent/folding.py` and `app/services/agent/subagent/runner.py` (roadmap T026).

## Phase 3: User Story 3 — Показать проверяемые источники и честный статус (Priority: P2)

**Goal**: top-level numbering is coherent, source references survive message persistence/F5, and partial work is explicitly marked.

**Independent Test**: merge two branches with overlapping local IDs, persist/reload the answer, and verify correct source mappings and an explicit partial cause after a rejected/failed tool.

- [X] T005 [P] [US3] Add regressions for merged source numbering, persisted web sources and incomplete delegation UI state in `tests/test_web_sources_persist.py` (roadmap T027).
- [X] T006 [US3] Merge child web sources and citations into the coordinator context, assign final display numbers, and expose completeness plus failure reasons in `app/services/agent/tool_call_handler.py`, `app/services/agent/subagent/runner.py` and `app/services/agent/subagent/folding.py`; retain the existing UI rendering contract (roadmap T027).
- [X] T007 [US3] Run targeted checks and feature acceptance from `specs/020-delegation-provenance/quickstart.md`; record results in `docs/audit-progress.md`, update `tasks/todo.md` and `specs/README.md` (roadmap C09).

## Dependencies & Execution Order

- US1 → US2 → US3 in order: later stories rely on normalized citations and evidence introduced in US1.
- Within each story, add/adjust regression cases with the implementation in the same change; tasks are sequential where they touch the same files.
- No database migration or new external contract is planned.

## MVP

US1 and US2 deliver the evidence chain and stable citations. The complete roadmap package also requires US3 before feature 020 is closed.
