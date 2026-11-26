# Feature Specification: mcp-main-loop-bridge

**Feature Branch**: `026-mcp-main-loop-bridge` | **Created**: 2026-10-22 | **Status**: Draft
**Input**: T041–T042 from `tasks/todo.md`; capability map `capability-map.md`.

## Objective

Ensure MCP calls that use async database resources or SD execution share the web-chat process lifecycle, async resource ownership, and the same heavy-job/SD serialization used by chat, without calling the service's own HTTP API.

## User Scenarios and Acceptance

### P1 — MCP and chat share SD execution

An MCP client requests an image while a chat SD task is active. MCP waits in the same queue and cannot exceed configured SD concurrency. Cancellation and shutdown remain cooperative.

**Test**: invoke MCP handler and chat executor concurrently with a mocked SD operation; assert shared queue/limit, no direct HTTP self-call, and correct cancellation result.

### P2 — Async MCP database tools use the app loop

An MCP client extracts a document or starts a subagent while chat is using async PostgreSQL. The operation uses the app-owned event loop and does not create a nested `asyncio.run` loop or cross-loop pooled connection.

**Test**: sequential and concurrent calls on the MCP transport use the registered app loop; database sessions close cleanly after cancellation.

### P3 — Dedicated PostgreSQL acceptance

The operator can verify MCP document and subagent calls using a dedicated test database, with chat active and SD cancellation mocked, without touching production conversations or generating images.

**Test**: isolated integration run creates only test fixtures and proves no leaked session, closed loop, or blocked queue worker.

## Functional Requirements

- **FR-001**: MCP async handlers must not call `asyncio.run` for app-owned async operations.
- **FR-002**: MCP database and ToolExecutor work must execute on the registered application event loop, or use explicitly isolated async resources with documented lifecycle.
- **FR-003**: MCP SD tools must route through the same `ToolExecutor` and `heavy_job_queue` as chat; no MCP bypass of SD serialization.
- **FR-004**: MCP must not HTTP-call its own `:8091` endpoint.
- **FR-005**: Shutdown and cancellation must stop new work, drain/cancel queued work, and avoid orphaned tasks.
- **FR-006**: Integration tests must use an explicitly configured isolated PostgreSQL URL and mocked external SD; never infer a test DB from `.env` or production URL.

## Boundaries

Preserve MCP tool names and argument contracts. Do not change the external LLM or SD services. No production DB, conversation, or image generation in tests. No new migration unless required by an approved data-model change.

## Success Criteria

- **SC-001**: Repeated MCP document/subagent calls do not create nested event loops or fail from a closed loop.
- **SC-002**: Chat and MCP SD calls share one configured execution limit.
- **SC-003**: Cancellation and shutdown leave no orphaned MCP or heavy-job tasks.
- **SC-004**: Dedicated PostgreSQL acceptance passes with mocked SD and no production data access.
