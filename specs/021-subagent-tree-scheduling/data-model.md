# Модель данных: Планирование дерева субагентов

## SubagentTreeBudget

Живёт в `ConversationToolState` одного хода и разделяется всеми потомками.

- `started_at_monotonic`, `deadline_monotonic`
- `max_runs`, `runs_started`
- `max_tool_calls`, `tool_calls_started`
- `max_live_runs`, `live_runs`
- При исчерпании возвращает один из причинных кодов `subagent_run_budget_exhausted`, `subagent_tool_call_budget_exhausted`, `subagent_live_run_limit`, `subagent_tree_deadline_exceeded`.

## ComputePermitLease

Временное владение одним asyncio compute permit. Переходы: `held` → `suspended` → `held`, либо `held/suspended` → `released`. Suspend/release идемпотентны; reacquire отменяется по cancel/deadline.

## SubagentRun

Существующие run records продолжают использовать queued/running/succeeded/failed/cancelled/rejected. Live counter охватывает queued/running nodes и освобождается после любого terminal outcome. DB схема не меняется.

## Tool call

Перед внешним handler side effect потребляет общий tree tool-call budget. Повторяемые calls дополнительно проходят существующий anti-loop limit.

## Инварианты

- `0 <= live_runs <= max_live_runs`.
- `0 <= compute permits held <= max_concurrent_subagents`.
- Ожидание ребёнка не держит compute permit.
- Каждый успешный acquire имеет ровно один release.
- После deadline не начинается новый run/tool side effect.
- SD semaphore остаётся глобальным на процесс и сериализует генерации.
