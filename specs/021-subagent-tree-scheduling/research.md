# Research: Планирование дерева субагентов

## Decisions

- **Два независимых ограничения**: `max_concurrent_subagents` remains compute concurrency=2; a separate live-run cap=6 allows parents waiting on children to remain tracked without consuming compute permits. This supports two parent→specialist chains under the existing permit limit.
- **Permit suspension at spawn boundary**: only the parent worker which currently owns a compute lease suspends it while the `spawn_subagent` tool awaits its child. After child completion, it reacquires before returning to its own LLM loop. Cancellation/deadline interrupt reacquisition.
- **Per-turn shared budget**: reuse `ConversationToolState`, already passed from coordinator through all descendants. Lazily initialize once when the first spawn occurs. Defaults: 8 subagent runs, 40 tool calls across the tree, 180s tree deadline.
- **Tree exhaustion as partial result**: do not set user cancel event; return a structured fold reason, preserving evidence already collected. Existing `SubagentRunStatus` enum remains unchanged.
- **Per-process SD serialization** remains the existing `_SD_TOOL_SEMAPHORE`; tree limits do not wrap or replace it.

## Existing behavior checked

`handle_spawn_subagent` currently acquires the tree semaphore then waits for `SubagentRunner.run`; nested parents retain their permit while the child tries to acquire the same semaphore. `SubagentRunner.run` supports one-run timeout and cancellation-aware slot acquire, but no whole-tree budget. `ConversationToolState` is already shared across worker tool executors and tracks anti-loop counts.

## Alternatives considered

- Replace the semaphore with a queue/worker pool: unnecessary new infrastructure and changes fairness semantics.
- Increase the semaphore size: hides starvation and changes compute concurrency.
- Cancel the whole user turn on tree budget expiry: loses independent branches and partial results.
- Persist budget counters in the database: per-turn coordination only; no migration needed.

## Open questions

None. The initial default budgets are explicit, finite and can be tuned through config later.
