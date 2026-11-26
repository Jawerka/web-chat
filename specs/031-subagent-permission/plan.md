# Implementation Plan: Разрешение субагентов в беседе

**Branch**: `031-subagent-permission` | **Date**: 2026-11-25 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/031-subagent-permission/spec.md`

## Summary

Добавить у каждой беседы булево разрешение делегирования (`subagents_enabled`, по умолчанию `false`) и чекбокс у поля ввода. Переключение сохраняет состояние этой беседы и запоминает предпочтение новых чатов в `localStorage`. Выключенное значение убирает `spawn_subagent` из schema и инструкций координатора; сервер отклоняет вызов до слота. Уже начатый ход держит снимок; живое дерево не отменяется автоматически. Внешний MCP не меняется.

## Technical Context

**Language/Version**: Python 3.12, JavaScript ES modules, CSS

**Primary Dependencies**: FastAPI, SQLAlchemy async, Alembic, Uvicorn

**Storage**: PostgreSQL production; isolated SQLite in pytest; browser `localStorage` только для предпочтения новых чатов

**Testing**: pytest (isolated SQLite, titles `[pytest]`), Ruff; browser acceptance after API/UI wiring

**Target Platform**: Linux LAN server (CT107) and modern browsers

**Project Type**: web application (FastAPI + static chat UI)

**Performance Goals**: PATCH разрешения без заметной задержки; ход не делает лишних round-trip после снимка

**Constraints**: Alembic only; no MCP change; no auto-cancel of live tree; snapshot of in-progress turn; API omit → `false`

**Scale/Scope**: one operator; one boolean per conversation plus one browser default

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- I specification first: PASS — spec.md and this plan precede code.
- II new work on existing baseline: PASS — 031 sits on closed 007/028, not a snapshot rewrite.
- III LAN single operator: PASS — checkbox, no new service/SPA/broker; browser-local default is acceptable.
- IV layered architecture: PASS — routers validate, repositories persist, orchestrator/tool executor enforce.
- V no base64 in LLM context: PASS — no media-path change.
- VI tests on behavior change: PASS — isolated pytest for migration, REST, gate, snapshot.
- VII language split: PASS — Russian spec/UI labels; English field `subagents_enabled`.
- VIII operational simplicity: PASS — Alembic; restart only web-chat after acceptance.
- IX one active feature: PASS — `.specify/feature.json` → `specs/031-subagent-permission`; 030 tasks `[x]`.

Post-design re-check: same PASS. MCP left unchanged by design (FR-015), not a constitution violation.

## Architecture Decisions

1. Additive column `conversations.subagents_enabled` Boolean NOT NULL DEFAULT false; Alembic `down_revision = c3d4e5f6a7b8`. Downgrade drops the column.
2. REST: field on `ConversationOut`; optional on create/from-image/PATCH. Missing create value → false. PATCH `None` leaves the column unchanged.
3. UI default key `webchat_subagents_enabled_default`; absent key is false. Main create and gallery `from-image` send the stored value explicitly.
4. `tools_for_preset_slug(..., subagents_enabled=True)` strips `spawn_subagent` when false. Orchestrator `handle_user_message` and regenerate read `conversation.subagents_enabled` once and pass that snapshot into tools, coordinator suffix, and `ToolExecutor`.
5. `ToolExecutor` already rejects unknown names via `allowed_tool_names`. Add explicit snapshot flag and reject in `handle_spawn_subagent` before progress/slot. MCP and nested spawn default the flag to allowed so this feature does not shrink the external MCP contract.

## Project Structure

```text
specs/031-subagent-permission/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── conversations-subagents-enabled.md
└── tasks.md

app/db/models.py
app/db/repositories.py
alembic/versions/d4e5f6a7b8c9_conversation_subagents_enabled.py
app/api/schemas.py
app/api/conversations.py
app/api/conversation_import.py
app/services/conversation_import_service.py
app/integrations/tool_definitions.py
app/services/agent/orchestrator.py
app/integrations/tool_executor.py
app/integrations/tools/handlers.py
templates/chat.html
static/css/chat-composer.css
static/js/chat.js
static/js/chat-conversations.js
static/js/chat-settings.js
static/js/gallery-common.js
tests/test_conversation_subagents_enabled.py
tests/test_alembic_migrations.py
```

**Structure Decision**: existing FastAPI + static UI tree; no new service.

## Risks

| Risk | Mitigation |
|---|---|
| UI toggle without server gate | Strip tool + skip coordinator suffix + reject in executor/handler |
| PATCH title clears flag | Optional `bool \| None = None` on update schema |
| In-progress turn sees mid-flight toggle | Snapshot at turn start; later requests re-read row |
| MCP accidentally disabled | Default `subagents_enabled=True` on executor when not passed |
| Failed PATCH leaves optimistic UI | Revert checkbox and show existing chat error |

## Checkpoints

1. Migration sets existing rows false; create without field is false.
2. Disabled turn has no `spawn_subagent` and rejects a direct call.
3. Two conversations keep independent values; new chat inherits browser default.
4. Toggle during a turn does not change that turn's snapshot.
5. Isolated tests + browser checkbox pass before production Alembic/`./restart.sh`.
