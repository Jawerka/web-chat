# Tasks

## Story 1 — Scoped vision input
- [x] T049.1 Resolve image IDs and check conversation/source-message scope.
- [x] T049.2 Build normal multimodal vision parts through existing helpers; filter unavailable files.
- [x] T049.3 Add tests proving authorized image inclusion, foreign exclusion, and no base64.

## Story 2 — Honest image result
- [x] T050.1 Write Russian role prompt separating generated/modified/visually checked.
- [x] T050.2 Derive deterministic SD action labels and unverified-output warning from tool trace.
- [x] T050.3 Test successful img2img/generation never claims visual inspection.

## Story 3 — Evaluation
- [x] T051.1 Add 10–15 fixed direct/delegated mock scenarios.
- [x] T051.2 Run deterministic harness and record completeness, provenance, image behavior, duration, LLM-call count, cancellation.
- [x] T051.3 Document mock-only limits and suitable/unsuitable delegation profiles.

## Validation
- [x] Ruff, focused worker tests, and mock evaluation.
- [x] Update audit progress, task roadmap, and HANDBOOK.
