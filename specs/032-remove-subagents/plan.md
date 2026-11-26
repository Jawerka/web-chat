# План реализации: Полное удаление функциональности субагентов

**Branch**: 032-remove-subagents | **Date**: 2026-11-25 | **Spec**: spec.md

## Summary

Удалить исполнение и все управляющие поверхности субагентов из веб-чата и MCP. Убрать composer-чекбокс, дерево и команды WS, управление запусками, инструменты spawn/fetch, роли, системные инструкции, ограничения и runtime-код. Сохранить записи запусков переименованием таблицы в архив; не терять исторические сообщения. Обычный web_search, поиск документов, SD и внешние MCP-инструменты остаются самостоятельными функциями.

Спецификация 032 заменяет незавершённую пользовательскую фичу 031 по прямому запросу владельца. T020 в 031 остаётся незавершённой/суперседированной; исторические спеки 007–031 не переписываются.

## Technical Context

**Language/Version**: Python 3.12, JavaScript ES modules, CSS  
**Dependencies**: FastAPI, SQLAlchemy async, PostgreSQL, SQLite, Alembic, FastMCP  
**Storage**: Production PostgreSQL; SQLite startup migrations for local installs  
**Testing**: Isolated pytest, Ruff, Node syntax checks, browser acceptance  
**Target**: Linux LAN server, modern browsers, external MCP clients  
**Constraints**: No LLM/SD host changes; only web-chat restart; no loss of historical run rows; preserve user messages and unrelated tool contracts  
**Scope**: Disable web chat delegation and remove MCP subagent entry points; keep general web search and document/SD tools  
**Unknowns**: None. Existing code shows shared citation/document-fold helpers must move out of the subagent package before deleting it.

## Constitution Check

- I. Specification first: PASS — feature 032 spec and plan precede code.
- II. Work stays on the established baseline; no as-is snapshots edited: PASS.
- III. No new services or infrastructure: PASS.
- IV. Preserve api → services → integrations → db; MCP remains external-facing: PASS.
- V. No media/base64 behavior changed: PASS.
- VI. Behavior change gets isolated regression coverage: PASS.
- VII. Russian UI/docs, English identifiers/contracts: PASS.
- VIII. Alembic for PostgreSQL; SQLite migration path; only web-chat restarts: PASS.
- IX. Owner explicitly superseded unfinished 031 with full removal; 032 records that dependency and preserves the open browser check as superseded, not falsely passed.

## Architecture Decisions

1. Remove spawn_subagent from tool definitions, schemas, registry, executor, handlers, MCP registration and WebSocket controls. Unknown legacy controls return the existing unsupported-message response without side effects.
2. Remove subagent-only context, scheduling, slot and budget fields from ToolExecutor, TurnContext, orchestrator and ConversationToolState.
3. Delete the subagent runner/roles/limits/status/control/snapshot modules. Move independently used document compaction and web citation helpers to app/services/agent/tool_result_helpers.py; move web_search_query to a general web-search service. Remove worker-only fetch_url from chat and MCP surfaces.
4. Remove tree persistence/recovery, status snapshots, UI rendering/actions, and subagent fields from public conversation/message/generation responses. Strip legacy subagent snapshot keys during message serialization so old histories remain readable without exposing a dead control tree.
5. Archive existing subagent_runs by renaming it to subagent_runs_archive in Alembic and SQLite startup migration. Drop the active ORM/repository mapping. Keep the archived rows untouched and do not create a UI/API for the archive.
6. Remove conversations.subagents_enabled, its REST fields and browser preference. PostgreSQL migration drops the setting; SQLite leaves any old column inert to avoid table-rebuild risk. Old client fields are ignored by request schemas and cannot enable delegation.
7. Preserve historical SDD specs 007–031 and audit reports as provenance. Update active docs (README.md, HANDBOOK.md, docs/Sys-prompt.md, .env.example, relevant deployment/API docs) to describe current behavior without subagents.

## Project Structure

- app/integrations/tool_definitions.py, tool_schemas.py, tool_executor.py, tools/handlers.py — remove spawn and worker-only fetch tool.
- app/integrations/mcp_server.py — remove spawn/fetch registration while keeping search, document and SD tools.
- app/api/websocket.py, ws_events.py, messages.py, schemas.py, conversations.py, conversation_import.py — remove controls, snapshots and setting field.
- app/services/agent/orchestrator.py, tool_call_handler.py, history_builder.py, message_persister.py, streaming_draft.py, generation_state.py, turn_context.py, conversation_tool_state.py, turn_recovery.py — remove tree lifecycle and recover only normal turns.
- app/services/agent/tool_result_helpers.py, app/services/web_search_service.py — shared non-subagent helpers retained for direct tools.
- app/services/agent/subagent/ — delete runtime package.
- app/db/models.py, repositories.py, migrate.py, alembic/versions/ — archive history and remove active setting mapping.
- templates/chat.html, static/js/chat.js, chat-messages.js, chat-ws.js, chat-labels.js, static/css/chat-composer.css, chat-messages.css, static/js/chat-conversations.js, gallery-common.js — remove toggle, tree, actions and preference plumbing.
- tests/ — remove subagent tests/evaluation; preserve and adjust direct web search, MCP, document and ordinary streaming coverage; add explicit removal/compatibility regressions.
- Active documentation updated; numbered historical specs retained unchanged.

## Risks and Mitigations

| Risk | Mitigation |
|---|---|
| A non-subagent tool imports helper code from subagent/folding.py | Extract and test document/citation helpers before deleting the package |
| Old conversations contain true flags and old message snapshots | Remove active schema fields, ignore old values and strip snapshots from public output |
| Existing run rows would be lost | Rename the table; verify row count survives on isolated PostgreSQL and SQLite |
| Old clients send removed WS controls | Return safe unsupported message type; prove no turn/run/DB side effect |
| Removing fetch_url affects external MCP clients | Document it as intentionally removed with worker/network-page delegation; keep web_search and document search |
| Huge dirty worktree includes unrelated in-progress fixes | Apply narrow scripted edits; inspect focused diffs and full status; do not reset/revert unrelated files |

## Release Sequence

1. Complete and review spec/design/tasks.
2. Establish production baseline with ./restart.sh status; query active turns and run-table counts only.
3. Implement and validate on isolated SQLite/PostgreSQL; do not run pytest cleanup against production.
4. Before schema change, back up PostgreSQL using existing backup workflow.
5. Apply Alembic, verify archived row count, restart only web-chat, inspect health and MCP tool list.
6. Browser acceptance for new conversation, old conversation/history, direct web_search, and absence of all subagent UI.
7. Keep no commits unless explicitly requested.
