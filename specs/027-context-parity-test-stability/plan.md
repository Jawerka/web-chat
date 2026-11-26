# Implementation Plan: context-parity-test-stability

**Branch**: `027-context-parity-test-stability` | **Date**: 2026-10-22 | **Spec**: `spec.md`

## Order

1. Search runtime and tests for duplicate `prepare_regenerate_turn_messages`; retain the executed orchestrator path and remove only the orphaned wrapper/imports.
2. Capture normal/regenerate payloads in existing fixtures and assert macros, RAG, tools, attachments, and image parts explicitly.
3. Inventory fragile JS source checks; replace only those that can be run in the existing JS environment with behavior checks.
4. Inspect pytest fixtures and targeted prior failures; reset only owned loop/tasks/logging state.
5. Run the same targeted modules in normal and reversed order and document unresolved baseline failures.

## Constraints

No prompt meaning changes, no blanket xfails, no production access. This package was accepted by T045 on 2026-10-22 after isolated suite, C12 browser acceptance, verified backup/rollback, and controlled release.
