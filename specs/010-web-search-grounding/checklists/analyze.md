# Analyze Report: 010-web-search-grounding

**Date**: 2026-08-14  
**Mode**: read-only cross-artifact check  
**Artifacts**: spec.md, plan.md, tasks.md (+ research/data-model/contracts)

## Summary

| Severity | Count |
|----------|-------|
| CRITICAL | 0 |
| HIGH | 0 |
| MEDIUM | 1 |
| LOW | 1 |

**Verdict**: Implement разрешён (0 CRITICAL / 0 HIGH).

## Constitution

| Article | Status |
|---------|--------|
| I Spec as source | OK — tasks map to FR |
| III No microservice | OK |
| IV In-process tools / no MCP self-call | OK — FR-012 + plan |
| VI Tests | OK — test tasks per story |
| VII Language | OK |
| VIII Ops | OK — T027 restart web-chat only |
| IX One feature | OK — 010 active |

## FR → Tasks coverage

| FR | Tasks | Gap |
|----|-------|-----|
| FR-001 id 1…N | T003, T006 | — |
| FR-002 results_text | T003, T006 | — |
| FR-003 cite-or-abstain | T008–T010 | — |
| FR-004 web_sources persist | T012–T013, T021 | — |
| FR-005 no parse model text | T011 | — |
| FR-006 UI live + block | T015–T017 | — |
| FR-007 tool_done summary | T014 | — |
| FR-008 fold ingest | T019–T020 | — |
| FR-009 matrix unchanged | T025 | — |
| FR-010 snippet/dedupe | T001, T003 | — |
| FR-011 anti-loop web | T022–T023 | — |
| FR-012 in-process | plan constraint | implicit OK |

## SC → Tasks

SC-001…006 покрыты T006, T011, T015–T017, T018, T022, T025, T027.

## Issues

### MEDIUM-1 — T005 location soft

Helper merge web sources «folding.py or util» — implementer должен выбрать одно место и не дублировать. Не блокирует.

### LOW-1 — US2/US3 overlap on sources merge

T012 и T021 оба трогают сбор sources; порядок: foundation → US1 → US2 collect → US3 fold → merge в T021. Документировано в Dependencies.

## Duplication / Ambiguity

- Нет противоречия «auto-fetch» vs matrix.
- Контракт `results_text` required на ok — согласован plan/research/tasks.

## Remediation

Не требуется до implement. MEDIUM-1 закрыть выбором файла при T005.
