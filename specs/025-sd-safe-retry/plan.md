# Implementation Plan: sd-safe-retry

**Branch**: `025-sd-safe-retry` | **Date**: 2026-10-22 | **Spec**: `spec.md`

## Approach

Extend `sd_post_json` with operation safety semantics: generation endpoints treat post-send timeouts as unknown outcome; safe connection-establishment failures keep their bounded retry. Raise a dedicated unknown-outcome exception and map it to a clear SD generation message. Keep existing response/status behavior and successful-output persistence.

## Verification

Update `tests/test_sd_http.py` to assert one call for `ReadTimeout` and bounded retry for `ConnectTimeout`. Add caller-level assertion for surfaced message and preservation of already saved outputs. Run targeted Ruff/pytest in isolated copy without network.

## Risk

Exception type must reliably distinguish pre-send from post-send failures. Generic timeout must be conservative. Never convert ambiguous outcome to a retry.
