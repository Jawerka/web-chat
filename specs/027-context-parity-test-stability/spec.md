# Feature Specification: context-parity-test-stability

**Feature Branch**: `027-context-parity-test-stability` | **Created**: 2026-10-22 | **Status**: Draft
**Input**: T043–T044 from `tasks/todo.md`.

## Objective

Keep the executed normal and regenerate message builders as the source of truth, remove the unused duplicate orchestration path, and make tests validate behavior while cleaning up event-loop-bound state between runs.

## User Scenarios & Acceptance

### P1 — Normal and regenerate prompts stay consistent

A user resends or regenerates a turn containing macros, images, RAG, or tools. The executed builders preserve the same contract and do not silently lose content.

**Test**: compare normal/regenerate payload fixtures for shared semantics while allowing intentional history/system differences.

### P2 — Test suite is order-independent

A developer runs focused tests in either order and receives the same meaningful assertions without stale tasks, loop singletons, or logging state.

**Test**: run the same subset in original and reversed order; no xfail masking and no unexplained baseline failures.

## Requirements

- **FR-001**: Retain the executed normal turn builder and executed regenerate path.
- **FR-002**: Remove only the unreferenced duplicate regenerate-history builder after confirming no runtime/test references.
- **FR-003**: Preserve payload behavior for macros, RAG, tools, attachments, and image availability.
- **FR-004**: Replace brittle JavaScript source-string tests with tests of observable behavior where feasible.
- **FR-005**: Reset test-owned background tasks, event-loop-bound singletons, and logging state without weakening assertions.
- **FR-006**: Do not claim suite stability until same tests pass in normal and reversed order and legacy failures are explained.

## Success Criteria

- **SC-001**: No runtime references to removed duplicate function remain.
- **SC-002**: Existing prompt payload fixtures pass unchanged for shared semantics.
- **SC-003**: Selected async-sensitive tests pass in normal and reversed order.
- **SC-004**: All historical suite failures are classified, with no new blanket xfails.
