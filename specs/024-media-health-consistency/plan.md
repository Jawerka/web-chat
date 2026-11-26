# Implementation Plan: media-health-consistency

**Branch**: `024-media-health-consistency` | **Date**: 2026-10-22 | **Spec**: `spec.md`

## Summary

Implement T037–T039 as three independent slices: metadata-only ACL plus lazy original media load; integration profile defaults retaining user configuration; and model-list mismatch reporting through health/config API and chat settings.

## Technical Context

- Python 3.12, FastAPI, SQLAlchemy async, pytest, Ruff; JavaScript/HTML client and Vitest extension tests.
- Storage remains existing PostgreSQL/media cache; no migration.
- Target: Linux web-chat profile `.38`, LLM `.37`; do not touch live external services.
- Tests run in isolated copy, as `nobody`, with temporary SQLite and network disabled where applicable.

## Order and Checkpoints

1. T037: metadata ACL, valid cache-hit path, miss/corruption fallback; run media access/cache tests.
2. T038: update `.env.example` and extension defaults; verify stored overrides and extension tests.
3. T039: return configured model-match state, expose it in settings UI; test match/mismatch/auto.
4. Run targeted suite, record exact evidence, keep manual acceptance/release gates separate.

## Risks

- Cache reads must not bypass authorization.
- A listed-model mismatch does not prove an alias is unusable; copy must remain cautious.
- Existing extension overrides must remain unchanged.
- Release requires C12 acceptance and sufficient space for full backup and rollback snapshot.

## Structure

`app/services/media_service.py`, `app/db/repositories.py`, `app/services/health_service.py`, `app/api/config_api.py`, `static/js/chat-settings.js`, `templates/chat.html`, extension defaults, and focused tests under `tests/` and the Booru extension.
