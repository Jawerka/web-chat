# Implementation Plan: Явный web search и grounding ответа

**Branch**: `010-web-search-grounding` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/010-web-search-grounding/spec.md`

## Summary

Сделать web search явным для оператора и приземлённым для модели: нумерованные hits `id` 1…N + human-readable блок для cite `[n]`; cite-or-abstain в промптах; серверный `content_json.web_sources` из реальных tool-results (search + fetch + fold); UI live «Поиск в интернете…» и блок «Источники из сети» (зеркало RAG); fold субагента `web` ingest'ит `web_search.results`; snippet ~400; anti-loop count для `web_search`/`fetch_url` (max 3/turn). Матрица tools 009 без изменений; без auto-fetch; in-process ToolExecutor.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: FastAPI, существующий ddgs/`web_search_query`, vanilla JS UI, pytest

**Storage**: PostgreSQL/SQLite — поле `messages.content_json.web_sources` (JSON в существующей колонке; миграция схемы не нужна)

**Testing**: pytest (mock ddgs/fold/persist); без живого интернета в обязательном наборе; ruff на touched paths

**Target Platform**: web-chat `:8090` (LAN / WireGuard)

**Project Type**: монолит FastAPI + Jinja/vanilla JS

**Performance Goals**: snippet clip ~400; ≤ `WEB_SEARCH_MAX_RESULTS` hits; anti-loop ≤3 web-tool/turn; UI блок источников без заметной задержки относительно RAG

**Constraints**: конституция III–IV, VIII–IX; in-process ToolExecutor; no MCP self-call; no microservice; tool matrix unchanged; no auto-fetch; не рестартить LLM/SD

**Scale/Scope**: один оператор; один путь chat + MCP для формата hits; UI только чат-лента

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Статья | Вердикт | Как соблюдаем |
|--------|---------|----------------|
| I Spec as source | PASS | Поведение из `spec.md`; код после tasks |
| II As-is snapshots | PASS | 010 — новая фича поверх закрытой 009 |
| III LAN operator | PASS | Нет микросервиса/SPA; UX источников важнее «тишины» |
| IV Layers | PASS | Сбор sources в services/turn; handlers → web_fetch; чат не self-call MCP |
| V No base64 in LLM | PASS | Hits — URL/текст; dual format text+JSON без base64 |
| VI Tests | PASS | pytest на format/fold/persist/anti-loop/labels; HANDBOOK §14.4 |
| VII Language | PASS | specs RU; код EN; JSON keys EN; UI labels RU |
| VIII Ops | PASS | Только `./restart.sh` web-chat; промпты через Sys-prompt → seed/migrate |
| IX One feature | PASS | Активная `specs/010-web-search-grounding`; 009 закрыта |

**Post-design re-check**: PASS. `web_sources` — тот же паттерн, что `rag_sources` (content_json). Fold расширяет существующий ingest. Anti-loop расширяет `ConversationToolState` множеством WEB_TOOL_NAMES рядом с SD. Dual LLM payload остаётся in-process.

## Project Structure

### Documentation (this feature)

```text
specs/010-web-search-grounding/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── web-search-result.json    # + id, results_text
│   ├── web-sources.json          # content_json.web_sources item/list
│   └── web-sources.md
├── checklists/
│   └── requirements.md
└── tasks.md                      # /speckit-tasks
```

### Source Code (repository root)

```text
app/services/agent/subagent/web_fetch.py       # id, dedupe URL, snippet cap, results_text
app/integrations/tools/handlers.py             # tool_done summary; optional sources emit
app/services/agent/tool_call_handler.py        # collect web_sources → TurnContext
app/services/turn_context.py                   # web_sources list
app/services/agent/message_persister.py        # persist content_json.web_sources
app/services/agent/subagent/runner.py          # ingest web_search.results
app/services/agent/subagent/folding.py         # quotes_from_web_search / helpers
app/services/agent/subagent/prompts.py         # cite-or-abstain + today line
app/integrations/tool_definitions.py           # cite [n]; fetch only from hits / spawn web
app/services/conversation_tool_state.py        # WEB tools anti-loop count
app/services/user_progress.py                  # stage web_search / fetch_url labels
docs/Sys-prompt.md                             # канон cite-or-abstain
app/db/seed.py / migrate.py                    # sync prompts if stored in DB
static/js/chat-labels.js                       # «Поиск в интернете…»
static/js/chat-message-blocks.js               # buildMessageWebSources
static/js/chat-messages.js / chat.js           # render + attach after turn
static/css/…                                   # styles зеркало RAG
docs/HANDBOOK.md                               # §9.6 grounding
tests/test_web_search.py                       # id, results_text, snippet cap
tests/test_web_sources_persist.py (new/extend) # web_sources not from model text
tests/test_subagent_fold_web.py (new/extend)   # fold ingest
tests/test_conversation_tool_state.py          # anti-loop web
```

**Structure Decision**: расширять существующие модули 009/007 (web_fetch, runner ingest, rag_sources-паттерн); не плодить микросервис и не тащить AUDIT-split orchestrator.

## Complexity Tracking

> Нет нарушений конституции, требующих justification.
