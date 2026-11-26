# Implementation Plan: Восстановление запусков субагентов после рестарта

**Branch**: `022-subagent-turn-recovery` | **Date**: 2026-10-22 | **Spec**: [spec.md](spec.md)

## Summary

Использовать существующий `source_user_message_id` как turn identity и добавить nullable `process_instance_id` в `subagent_runs`. Генерировать process UUID один раз на жизнь приложения, сохранять его при каждом новом run, выполнять идемпотентное recovery legacy/old-process queued/running после миграций и до запуска workers, а live-status фильтровать по активной паре conversation/user-message и текущему процессу.

## Technical Context

**Language/Version**: Python 3.12
**Primary Dependencies**: FastAPI lifespan, SQLAlchemy 2, Alembic, existing WebSocket ConnectionManager
**Storage**: PostgreSQL production + SQLite compatibility migrations
**Testing**: pytest in secret-free copy, temporary SQLite, PostgreSQL migration tested on disposable DB copy
**Target Platform**: Linux systemd web-chat
**Project Type**: FastAPI monolith with in-process turn orchestration
**Performance Goals**: Startup orphan cleanup completes before accepting work; live snapshot uses bounded indexed queries
**Constraints**: Preserve terminal history and partial artifacts; never replay unknown LLM/SD operations; schema changes only with migrations
**Scale/Scope**: T031–T033; one app process, conversations with historical SubagentRun rows

## Constitution Check

- Spec first and checklist: PASS.
- Alembic for PostgreSQL; idempotent SQLite migration: PASS.
- Startup recovery before job queue start: PASS.
- History and known partial results preserved: PASS.
- No automatic tool/SD replay or external service change: PASS.
- Targeted isolated migration/recovery/live-status tests: PASS.

## Design

- Define `PROCESS_INSTANCE_ID = uuid.uuid4()` in an existing focused recovery module, imported by repository/runtime paths. Tests can inject an explicit id into repository/recovery functions.
- Add nullable UUID `process_instance_id` and index to `SubagentRun`; SQLite stores UUID text, PostgreSQL uses SQLAlchemy Uuid. Existing records remain null through migration.
- Use `source_user_message_id` as canonical turn identity; propagate it to active-turn state when the user-message `ack` is emitted. Clear it when the background task completes.
- Startup sequence: `init_db()` completes migrations → `recover_orphaned_subagent_runs(PROCESS_INSTANCE_ID)` → queue/MCP/retention work starts. Rows in queued/running with process id null or not current become failed; result JSON remains intact and is marked partial with `process_restarted` warning.
- Recovery updates only eligible rows and runs transactionally. It never invokes the runner or any external tool. Terminal records are untouched, making repeat startup idempotent.
- `active_subagent_snapshots` queries only the active source user message and current process id. If there is no active turn, it returns no live rows. Historical terminal reconciliation remains unchanged.
- Keep source message association for REST/WS history; no schema-level turn table or duplicate turn id.

## Project Structure

```text
app/db/models.py
app/db/repositories.py
app/db/migrate.py
alembic/versions/<new>_subagent_process_instance.py
app/services/turn_recovery.py
app/main.py
app/api/ws_manager.py
app/api/websocket.py
app/services/generation_state.py
app/services/agent/subagent/snapshot.py
tests/test_turn_recovery.py
tests/test_generation_state.py
tests/test_subagent_ui_persist.py
```

**Structure Decision**: reuse existing model, startup lifespan, manager state and snapshot paths. Introduce only a focused recovery service and one Alembic revision.

## Complexity Tracking

No constitutional violations.
