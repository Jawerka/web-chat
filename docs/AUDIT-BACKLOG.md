# AUDIT-BACKLOG — web-chat

Сжато из `AUDIT-NEW.md` (2026-07-20). Полный текст — рядом в репо.

## P0
1. Split `agent_orchestrator.py` (~1419 LOC)
2. Split `chat.js` (~3286 LOC)
3. Pydantic types for tool arguments (`tool_executor.py`)

## P1
- Move business logic out of API routers
- DI container
- Strategy/registry for tools
- Frontend Store pattern

## P2/P3
- Settings split, ARCHITECTURE.md, integration tests, cosmetics

First step: orchestrator split.
