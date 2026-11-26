# Implementation Plan: mcp-main-loop-bridge

**Branch**: `026-mcp-main-loop-bridge` | **Date**: 2026-10-22 | **Spec**: `spec.md`

## Architecture Decision

MCP runs its transport in a background thread. Register async tool handlers and bridge their awaitables to the FastAPI lifespan event loop with `run_coroutine_threadsafe`; do not use self-HTTP. MCP SD operations call `ToolExecutor.run`, which routes synchronous SD work through the shared `heavy_job_queue` and standard result finalization. Record and clear loop ownership during app startup/shutdown; reject bridge calls after shutdown begins.

## Work Order

1. Add lifecycle-safe loop registration/bridge and unit tests for sequential, concurrent, post-shutdown calls.
2. Convert document, subagent, network, and SD MCP wrappers from `asyncio.run` to async handlers bridged to the app loop.
3. Route SD generation through `ToolExecutor` so chat/MCP share concurrency, cancellation and persistence behavior.
4. Add isolated PostgreSQL acceptance using a dedicated opt-in test URL. Mock SD/network calls and exercise concurrent chat plus cancellation.
5. Run focused tests and record exact results. Keep production restart behind backup and C12/C14 gates.

## Risks and Mitigations

- Bridge deadlock if called from the app loop itself: detect same-loop calls and await directly.
- Shutdown races: clear loop ownership only after MCP is stopped; fail promptly once shutdown is signaled.
- Cross-loop futures: use `asyncio.wrap_future` only on the MCP transport loop and `run_coroutine_threadsafe` only from a foreign thread.
- Test DB accidentally points at production: require explicit `TEST_POSTGRES_URL` plus an allowlisted database name; never read `.env`.
