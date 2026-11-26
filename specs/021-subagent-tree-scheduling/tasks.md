# Tasks: Планирование дерева субагентов

**Input**: Design documents in `/specs/021-subagent-tree-scheduling/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, quickstart.md

## Phase 1: User Story 1 — Завершить вложенное поручение без голодания (Priority: P1)

**Goal**: a waiting parent releases compute capacity so its specialist can run.

**Independent Test**: two parents occupy both permits, spawn children, both children and parents complete; cancel/release races preserve exact permit capacity.

- [X] T001 [P] [US1] Add two-parent nested-spawn and permit-race regressions in `tests/test_subagent_depth.py` and `tests/test_subagent_runner.py` (roadmap T028).
- [X] T002 [US1] Implement separate live-run accounting and suspend/reacquire compute leases across child waits in `app/services/agent/subagent/limits.py`, `app/services/agent/subagent/runner.py`, `app/integrations/tool_executor.py` and `app/integrations/tools/handlers.py` (roadmap T028).

## Phase 2: User Story 2 — Ограничить суммарную работу дерева (Priority: P1)

**Goal**: all descendants share finite run, tool-call and elapsed-time budgets, with a useful partial result on exhaustion.

**Independent Test**: exhaust each shared budget at nested depths; no following run/tool side effect begins; exact exhaustion reason is returned and existing partial evidence is retained.

- [X] T003 [P] [US2] Add run/tool/deadline budget regressions in `tests/test_subagent_tree_budget.py` and `tests/test_conversation_tool_state.py` (roadmap T029).
- [X] T004 [US2] Add configurable tree limits and shared budget accounting in `app/config.py`, `app/services/conversation_tool_state.py`, `app/services/agent/subagent/limits.py`, and `.env.example` (roadmap T029).

## Phase 3: User Story 3 — Безопасно остановить конкурирующие ветки (Priority: P2)

**Goal**: cancel and failures release all resources without affecting independent branches or SD serialization.

**Independent Test**: cancel a queued child during permit handoff, fail one branch, finish another, and overlap two SD requests; no pending tasks or duplicate SD execution remain.

- [X] T005 [P] [US3] Add cancellation, independent-branch and SD serialization regressions in `tests/test_subagent_depth.py`, `tests/test_subagent_runner.py`, and `tests/test_parallel_tool_calls.py` (roadmap T030).
- [X] T006 [US3] Run targeted Ruff/pytest and feature acceptance from `specs/021-subagent-tree-scheduling/quickstart.md`; update `docs/HANDBOOK.md`, `docs/audit-progress.md`, `tasks/todo.md`, `specs/README.md` and close C10 (roadmap T030/C10).

## Dependencies & Execution Order

- US1 → US2 → US3; budget enforcement depends on the shared tree/permit lifecycle.
- Each story’s behavior regression and implementation remain in the same change; task order is sequential where files overlap.
- No schema migration, new service or external model change.

## MVP

US1 ends starvation. Complete US2 and US3 before closing this roadmap package because tree-wide budgets and cancellation are required for bounded behavior.
