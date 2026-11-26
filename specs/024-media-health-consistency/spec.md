# Feature Specification: media-health-consistency

**Feature Branch**: `024-media-health-consistency`
**Created**: 2026-10-22
**Status**: Implemented; acceptance and release pending
**Input**: T037–T039 from `tasks/todo.md`.

## Objective

Reduce redundant media reads, align integration defaults with the current web-chat profile, and make configured LLM model mismatches visible without silently changing behavior.

## User Scenarios & Testing

### P1 — Reuse authorized vision cache

A user sends an image already processed for LLM vision. The service verifies authorization from metadata before reading cached bytes, returns a valid cached result without loading the original BLOB, and repairs a missing or invalid cache from the source.

**Independent test**: repository mocks prove ACL precedes every byte query, cache hit avoids source read, and cache miss/corruption falls back.

### P2 — Use current integration defaults

An operator installs or resets the Booru/character aliases integrations and expects the current `.38` web-chat and `.37` LLM endpoints, while existing saved overrides keep working.

**Independent test**: default tests assert the new profile and preserve stored overrides.

### P3 — Understand configured model mismatch

A user selects a model alias not listed by the LLM models endpoint. The app reports the mismatch but keeps sending the configured name because aliases may be accepted outside the listing API.

**Independent test**: matching, mismatching, and automatic model cases exercise API and UI state without substituting a model.

## Requirements

- **FR-001**: Authorize media access before returning cached image bytes.
- **FR-002**: On valid cache hit, do not fetch the source media BLOB.
- **FR-003**: On cache miss or invalid cache, read the original and restore the derived cache.
- **FR-004**: Ship `.38`/`.37` integration defaults while preserving stored user overrides.
- **FR-005**: Expose configured model/list match as true, false, or unknown; mismatch must not degrade API health or replace the selected model.
- **FR-006**: Explain that an unlisted identifier may still be supported as an alias.

## Boundaries

Always retain access checks and existing user overrides. Do not contact production LLM or SD during fault tests. No schema migration, dependency, model substitution, or production service restart is part of this feature.

## Success Criteria

- **SC-001**: Valid cache hit returns identical derived data with zero source BLOB reads.
- **SC-002**: Unauthorized reads return no cached or original bytes.
- **SC-003**: Default and override tests pass for extensions.
- **SC-004**: Mismatch is visible without changing the selected model or declaring the health API unavailable.
