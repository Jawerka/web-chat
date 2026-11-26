# Tasks: Восстановление запусков субагентов

**Input**: Design documents in `/specs/022-subagent-turn-recovery/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, quickstart.md

## Phase 1: User Story 1 — Определить владельца запуска (Priority: P1)

- [X] T001 [P] [US1] Добавить model/repository migration regressions для старых rows и новых process ids (roadmap T031).
- [X] T002 [US1] Добавить `process_instance_id`, repository propagation, Alembic revision и SQLite migration (roadmap T031).

## Phase 2: User Story 2 — Завершать orphan runs (Priority: P1)

- [X] T003 [P] [US2] Добавить idempotence/partial preservation/start-order regressions (roadmap T032).
- [X] T004 [US2] Реализовать `turn_recovery` и вызвать после `init_db`, до старта очередей/приёмки (roadmap T032).

## Phase 3: User Story 3 — Фильтровать live status по ходу (Priority: P1)

- [X] T005 [P] [US3] Добавить тесты двух user turns для generation-status/connected/history (roadmap T033).
- [X] T006 [US3] Добавить active turn identity в WS manager/ack lifecycle и фильтр snapshots по turn/process; проверить и документировать, закрыть C11.

## Dependencies & Execution Order

- US1 → US2 → US3; recovery требует process identity/schema, live фильтр использует обе сущности.
- Каждый этап сначала покрывается регрессией, затем реализуется.
- PostgreSQL migration проверяется на disposable DB. Production rollout — только при свежем backup; rollback приложения не должен удалять schema column.
