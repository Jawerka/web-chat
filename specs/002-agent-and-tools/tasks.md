# Tasks: Агент и инструменты (as-is)

**Input**: `/specs/002-agent-and-tools/`

## Phase 1: Setup

- [x] T001 Каталог `specs/002-agent-and-tools/` и feature.json

## Phase 2: Foundational

- [x] T002 Карта модулей в `plan.md`
- [x] T003 Контракт tools в `contracts/agent-tools.md` и `preset-tools.json`

## Phase 3: User Story 1 - Ход (P1)

- [x] T004 [US1] Описать цикл LLM↔tools в spec.md / plan.md
- [x] T005 [US1] Сверить `orchestrator.py` и `tool_executor.py` (read-only)

## Phase 4: User Story 2 - Лимиты (P1)

- [x] T006 [US2] Зафиксировать anti-loop в spec и `conversation_tool_state.py` (read-only)

## Phase 5: User Story 3 - RAG/MCP/draft (P2)

- [x] T007 [US3] Зафиксировать MCP `:8091` и RAG в contracts
- [x] T008 [US3] Сверить `mcp_server.py`, `rag_injector.py`, `streaming_draft.py` (read-only)

## Phase 6: Polish

- [x] T009 Quickstart: health llm ok, порт 8091, preset-tools
- [x] T010 Status Implemented
