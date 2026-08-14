# Data model: 002-agent-and-tools

Новых таблиц нет. Используются Message, Conversation, DocumentChunk, Preset.

## AgentTurnResult

- Итог хода: сохранённое assistant-сообщение, признаки отмены/лимита

## ConversationToolState

- Счётчики вызовов tool за ход; порог `max_same_tool_per_turn`

## AssistantStreamDraft

- Промежуточный текст/json ассистента в БД на время стрима

## DocumentChunk

- Фрагменты для RAG (embedding + текст + attachment)

## Инварианты

- User message commit до LLM/SD
- Assistant `content_text` без `![](url)`
- Tool message в историю LLM — текст с URL, без image_url part
