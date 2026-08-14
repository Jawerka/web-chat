# Quickstart: 002-agent-and-tools

## Acceptance

1. `curl -sf -m 5 http://127.0.0.1:8090/api/health` — `llm` не `down` (на живом стенде ожидается `ok`).
2. `ss -ltn | grep 8091` или health MCP — порт MCP слушается.
3. Файлы: `app/services/agent/orchestrator.py`, `app/integrations/tool_executor.py`, `app/integrations/mcp_server.py` существуют (read-only).
4. Контракт `specs/002-agent-and-tools/contracts/preset-tools.json` совпадает с `PRESET_TOOL_NAMES` в `tool_definitions.py`.
5. Не менять код агента в этой фиче.

Ручной: в пресете txt2img запрос «нарисуй красный квадрат» → tool `generate_image` → картинка в чате.
