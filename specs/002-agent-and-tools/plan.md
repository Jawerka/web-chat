# Implementation Plan: Агент и инструменты (as-is)

**Branch**: `002-agent-and-tools` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

## Summary

Зафиксировать фактический цикл агента: `AgentOrchestrator` в `app/services/agent/`, in-process `ToolExecutor`, LLM OpenAI-compatible, MCP на `WEB_PORT+1` для внешних клиентов, RAG/макросы, anti-loop, `AssistantStreamDraft`. Код не менять.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: OpenAI async SDK, FastMCP, SQLAlchemy, httpx

**Storage**: messages + streaming draft в Postgres; embeddings при RAG

**Testing**: существующие `tests/test_agent_*.py`, `test_parallel_tool_calls.py`; не расширяем

**Target Platform**: процесс uvicorn на этом хосте; LLM `192.168.88.37:8989`

**Project Type**: in-process agent

**Performance Goals**: стрим токенов; SD не блокирует event loop бесконечно (семафор)

**Constraints**: docs-only; не рестартить LLM; в LLM нет base64

**Scale/Scope**: `MAX_TOOL_ROUNDS` (default 10), `MAX_SAME_TOOL_PER_TURN` (default 3), `MAX_HISTORY_MESSAGES`

## Constitution Check

PASS: I–IX. Не рефакторим оркестратор (статья II). Слои: WS → orchestrator → executor (IV). No base64 (V).

## Project Structure

```text
app/services/agent_orchestrator.py     re-export
app/services/agent/orchestrator.py     цикл хода
app/services/agent/tool_call_handler.py
app/services/agent/history_builder.py
app/services/agent/message_persister.py
app/services/agent/rag_injector.py
app/services/agent/llm_user_parts.py
app/services/agent/regenerate_builder.py
app/services/agent/types.py
app/integrations/llm_client.py
app/integrations/tool_executor.py
app/integrations/tool_definitions.py
app/integrations/mcp_server.py         :8091 /mcp
app/services/streaming_draft.py
app/services/conversation_tool_state.py
```

**Structure Decision**: текущая декомпозиция. Цель AUDIT «200–300 строк» — не этот снимок.

## Complexity Tracking

Нет нарушений.
