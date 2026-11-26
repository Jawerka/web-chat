# Implementation Plan: Управление деревом субагентов

**Branch**: 028-subagent-panel-control | **Date**: 2026-10-22 | **Spec**: [spec.md](spec.md)

## Summary
Расширить существующий учёт запусков, чтобы панель показывала восстанавливаемое дерево, а оператор мог отменить одну ветку и явно повторить выбранный failed run. Управление остаётся внутри FastAPI/WebSocket, SubagentRunner и текущей очереди.

## Technical Context
**Language/Version**: Python 3.12, JavaScript ES modules, CSS  
**Dependencies**: FastAPI, SQLAlchemy async, PostgreSQL/SQLite, Uvicorn  
**Storage**: PostgreSQL production; isolated SQLite and dedicated PostgreSQL acceptance  
**Testing**: pytest, Ruff, Node syntax/runtime harness  
**Target**: Linux LAN server and modern browsers  
**Performance**: event-driven updates; no polling loop  
**Constraints**: owner check, whole-turn cancel unchanged, Alembic only, no full trace, retry explicit, preserve queue/compute budgets  
**Scale**: one operator; bounded depth and run budgets

## Constitution Check
- I specification first: PASS.
- II new work on existing baseline: PASS.
- III no new services/brokers: PASS.
- IV API → services → integrations → db layering: PASS.
- V no base64 in LLM context: PASS.
- VI behavior regressions covered in isolated pytest: PASS.
- VII Russian UI/spec, English field names: PASS.
- VIII Alembic and web-chat-only restart: PASS.
- IX feature 028 active and sequential: PASS.

## Architecture Decisions
1. Add nullable model_name, retry_of_run_id and retry_input_json to SubagentRun using one additive Alembic migration.
2. Keep live cancel handles in process-local runner/control registry; persisted status remains canonical.
3. Add conversation-scoped WebSocket cancel/retry controls. Verify run belongs to connected accessible conversation before mutation.
4. Keep existing whole-turn cancel unchanged.
5. Retry inserts one linked run with original user-turn/tree parent and saved inputs, reapplying current role/depth/budget checks. It does not rewrite the assistant response or replay siblings.

## Project Structure
- app/api/websocket.py — validated conversation controls
- app/db/models.py and app/db/repositories.py — metadata, lineage, scoped operations
- alembic/versions/ — additive migration
- app/services/agent/subagent/status.py, snapshot.py and streaming_draft.py — public/restored tree
- app/services/agent/subagent/runner.py — model capture, branch cancellation and retry
- static/js/chat-messages.js and static/css/chat-messages.css — expandable tree and actions
- tests/test_subagent_status.py, test_subagent_cancel.py, test_subagent_retry.py

## Risks
| Risk | Mitigation |
|---|---|
| Cancel races with finish | Per-run signal, atomic terminal transition, sibling independence test |
| Retry duplicates external effect | Explicit click and warning; never retry automatically |
| Legacy run lacks input/model | Nullable fields, show unknown model, disable retry if input unavailable |
| Stale/foreign run id | Verify conversation id and owner on every control |
| Schema rollout | Nullable additive Alembic migration, dedicated PostgreSQL acceptance |

## Checkpoints
1. Payload and F5 restoration show two levels.
2. Cancel A preserves independent B and whole-turn Stop.
3. Retry creates one linked run, keeps original, reapplies limits.
4. Isolated quickstart and release health.
