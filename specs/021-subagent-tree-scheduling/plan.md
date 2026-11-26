# Implementation Plan: Планирование дерева субагентов

**Branch**: `021-subagent-tree-scheduling` | **Date**: 2026-10-22 | **Spec**: [spec.md](spec.md)

## Summary

Сделать вычислительный permit временным: родитель отдаёт его на время ожидания потомка, затем получает обратно с учётом cancel/deadline. Учёт живых запусков и общий бюджет хранить на одном объекте tool-state пользовательского хода, который уже наследуется всем деревом. Начальные конечные значения: 6 одновременно живых runs, 8 запусков на дерево, 40 tool calls, 180 секунд общего deadline; текущие 2 computational permits и одновременная SD=1 остаются отдельными ограничениями. Значения вынести в settings с defaults и `.env.example` именами, не менять `.env`.

## Technical Context

**Language/Version**: Python 3.12
**Primary Dependencies**: asyncio, existing ToolExecutor, ConversationToolState, SubagentRunner
**Storage**: existing `SubagentRun` state and JSON fold; no schema migration
**Testing**: pytest in secret-free network-isolated copy, temporary SQLite
**Target Platform**: Linux LAN web-chat systemd
**Project Type**: FastAPI monolith with in-process orchestration
**Performance Goals**: Waiting parent holds no compute permit; max concurrent model/tool work stays at 2
**Constraints**: Cancel-safe ownership; one SD generation at a time; no external host restart; partial results on budget exhaustion
**Scale/Scope**: T028–T030; one user turn, up to depth 2, bounded concurrent/live work

## Constitution Check

- Spec first: PASS.
- Layered/in-process architecture: PASS; no HTTP self-call or new service.
- Test behavior changes: PASS; concurrency, cancellation, budget and SD tests.
- Language split: PASS.
- No base64 / data migration / external restarts: PASS.
- One active feature: PASS; 020 closed, 021 active.

## Design

- `max_concurrent_subagents=2` remains the computation semaphore. A lease can be suspended while awaiting a child and reacquired under the shared cancel/deadline context. Release/acquire paths are idempotent and owned by a context manager/helper.
- Track `live_subagent_runs` separately; a queued/waiting live node consumes a live-run counter but not a compute permit. Register before waiting for compute; unregister in `finally`.
- Extend the shared per-turn `ConversationToolState` with lazy tree budget (created on first spawn), run/tool counters, monotonic deadline, and remaining-time checks. Every descendant gets the same object.
- Reject before a new run or tool side effect on exhausted budget. Return a compact rejected/partial fold with exact reason `subagent_run_budget_exhausted`, `subagent_tool_call_budget_exhausted`, `subagent_live_run_limit`, or `subagent_tree_deadline_exceeded`; retain already collected results.
- Each worker timeout is `min(existing run timeout, remaining tree deadline)`; permit waits race cancel and remaining deadline. Do not convert tree budget exhaustion into whole-turn cancellation.
- Keep `_SD_TOOL_SEMAPHORE` process-wide and unchanged. Existing role/depth/anti-loop checks remain in force.

## Project Structure

```text
app/config.py
app/services/conversation_tool_state.py
app/services/agent/subagent/limits.py
app/services/agent/subagent/runner.py
app/integrations/tool_executor.py
app/integrations/tools/handlers.py
tests/test_subagent_depth.py
tests/test_subagent_runner.py
tests/test_parallel_tool_calls.py
specs/021-subagent-tree-scheduling/{spec.md,plan.md,research.md,data-model.md,quickstart.md,tasks.md}
```

**Structure Decision**: add tree-state methods to existing per-turn state and a cancel/deadline-aware permit lease in existing subagent limits; no new subsystem.

## Complexity Tracking

No constitutional violations.
