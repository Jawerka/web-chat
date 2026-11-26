# Quickstart: MCP lifecycle bridge

Focused checks in the isolated staging copy:

- Ruff and `py_compile` for MCP bridge, FastAPI lifespan, shutdown, MCP handlers, and SD tools: clean.
- `tests/test_mcp_loop_bridge.py`, `tests/test_sd_http.py`, `tests/test_img2img_batch.py`, and MCP registration test: **13 passed**.
- `tests/test_mcp_sd_tools.py`: **1 passed**, mocked ToolExecutor; no SD request.
- `tests/test_mcp_postgres_acceptance.py`: **1 passed** against the temporary dedicated `web_chat_mcp_test_20261022` PostgreSQL database. It exercised document lookup and mocked subagent flow while an independent chat DB session was active and verified SD interrupt through a mock.
- The dedicated database was dropped after the test. No production conversation or external SD call was used.

Full isolated suite and controlled release completed 2026-10-22. Dedicated PostgreSQL migration acceptance passed; production MCP health was ok after restart.
