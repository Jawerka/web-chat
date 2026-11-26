# Feature Specification: sd-safe-retry

**Feature Branch**: `025-sd-safe-retry` | **Created**: 2026-10-22 | **Status**: Implementation pending
**Input**: Roadmap T040, task plan package 14.

## Objective

Prevent duplicate Stable Diffusion generations when an HTTP POST may have reached SD but the response timed out. Preserve bounded retries only when failure proves the request was not accepted.

## User Scenario and Acceptance

A user requests image generation. If TCP connection establishment fails, the client may retry within configured bounds. If the server may have accepted the POST but response reading times out, issue exactly one POST, return a clear outcome-unknown error, and preserve any completed outputs already discovered.

**Independent test**: mocked session raises `ReadTimeout`; exactly one POST occurs; result is explicitly ambiguous. Mock `ConnectTimeout`; configured safe retry count remains honored.

## Requirements

- **FR-001**: Never retry a generation POST after an ambiguous response timeout.
- **FR-002**: Continue bounded retries for a proven pre-send connection establishment failure.
- **FR-003**: Surface an explicit user-readable ambiguous-outcome error so callers do not imply that generation failed before starting.
- **FR-004**: Preserve already found output files if later work fails.

## Boundaries and Success Criteria

No production SD calls. No external SD service changes. Exactly one POST on `ReadTimeout`, and configured retry count on `ConnectTimeout`. Existing HTTP status retry policy remains unchanged unless it represents an accepted generation.
