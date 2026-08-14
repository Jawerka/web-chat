# Контракт агента и tools (as-is)

## Tools для LLM (`TOOL_DEFINITIONS`)

| name | Назначение |
|------|------------|
| `generate_image` | txt2img |
| `img2img` | перерисовка; init URL закрепляет сервер |
| `upscale_images` | апскейл |
| `extract_text` | PDF/DOCX/TXT/OCR |
| `get_gallery` | листинг generated (не SD HTTP) |

Фильтр: `tools_for_preset_slug(slug)`.

## MCP внешний

- URL: `http://<host>:8091/mcp` (streamable-http)
- Регистрация: `register_sd_tools`, `register_document_tools`
- Чат этот URL **не** вызывает

## LLM

- База: `LLM_BASE_URL` (`/v1`), модель `LLM_MODEL`
- Стрим: `complete_with_stream`
- Vision: URL `/media/asset/{id}/llm`

## Лимиты

- `MAX_TOOL_ROUNDS`, `MAX_SAME_TOOL_PER_TURN`, `MAX_HISTORY_MESSAGES`
- Таймауты: `LLM_TIMEOUT_SEC`, `REQUEST_TIMEOUT` (SD), `MCP_TIMEOUT` > REQUEST_TIMEOUT
