# Implementation Plan: SDD bootstrap

**Branch**: `000-sdd-bootstrap` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/000-sdd-bootstrap/spec.md`

## Summary

Закрепить SDD в живом web-chat без изменения прикладного кода: конституция, реестр, карта цикла, указатели в AGENTS/README, удаление одноразового гайда установки. Дальнейшая поддержка — spec-first по `specs/README.md`.

## Technical Context

**Language/Version**: Markdown / JSON governance; Python 3.11+ приложения не меняется

**Primary Dependencies**: GitHub Spec Kit 0.16.3, integration `cursor-agent`, skills в `.cursor/skills/speckit-*`

**Storage**: файлы `specs/`, `.specify/memory/`; БД не затрагивается

**Testing**: ручная приёмка `quickstart.md` (наличие файлов, grep гайда, `/api/health`); pytest не расширяем

**Target Platform**: Linux LXC `web-chat` (`/root/web-chat`)

**Project Type**: brownfield monolith + SDD overlay

**Performance Goals**: N/A (документация)

**Constraints**: не трогать `app/`, `templates/`, `static/`, `tests/`, `extensions/`, `.env`, `data/`; не рестартить LLM/SD; git не обязателен

**Scale/Scope**: одна фича governance; реестр 000–004

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Статья | Вердикт |
|--------|---------|
| I. Spec as source of truth | PASS — фича описывает governance; код приложения не патчится |
| II. As-is snapshot | PASS — 000 не содержит рефакторинга оркестратора/`chat.js` |
| III. LAN single operator | PASS — не добавляет SaaS/security theater |
| IV. Layers | PASS — слои кода не меняются |
| V. No base64 in LLM | PASS — не затрагивает медиа |
| VI. Tests on behavior change | PASS — поведение чата не меняется; тесты не переписываем |
| VII. Language split | PASS — спеки на русском |
| VIII. Operational simplicity | PASS — LLM/SD/Alembic не трогаем |
| IX. One active feature | PASS — указатель `specs/000-sdd-bootstrap` |

Post-design: те же гейты PASS. Complexity Tracking пуст.

## Project Structure

### Documentation (this feature)

```text
specs/000-sdd-bootstrap/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
└── tasks.md
```

### Source Code (repository root)

```text
.specify/memory/constitution.md
.specify/memory/next-steps.md
.specify/init-options.json
specs/README.md
specs/memory/constitution.md
.cursor/rules/web-chat-speckit-lang.mdc
.cursor/skills/speckit-*/SKILL.md
AGENTS.md
README.md
```

**Structure Decision**: overlay SDD рядом с монолитом. Прикладной `app/` в этой фиче не редактируется. Удаляется только одноразовый `sdd-agent-playbook.md` в корне.

## Complexity Tracking

> Нет нарушений конституции.
