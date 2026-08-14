# Research: 002-agent-and-tools

## Решение: tools in-process

- **Decision**: чат вызывает `ToolExecutor` напрямую; MCP — только внешние клиенты.
- **Rationale**: меньше hop, один `PUBLIC_BASE_URL`.
- **Alternatives considered**: чат → HTTP MCP localhost (лишняя сеть).

## Решение: фильтр tools по slug пресета

- **Decision**: `PRESET_TOOL_NAMES`: default extract+gallery; image_gen generate+upscale+gallery; img2img img2img+upscale; document_analysis extract_text.
- **Rationale**: код `tools_for_preset_slug`.
- **Alternatives considered**: все tools всегда (осталось для unknown slug).

## Решение: anti-loop + семафор SD

- **Decision**: `max_same_tool_per_turn` + `_SD_TOOL_SEMAPHORE`.
- **Rationale**: живой код `conversation_tool_state` / `tool_call_handler`.
- **Alternatives considered**: только MAX_TOOL_ROUNDS (недостаточно против повтора img2img).
