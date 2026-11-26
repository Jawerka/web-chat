# Исследование текущего кода

- `AssistantStreamDraft.on_reasoning_delta` добавляет текст в память и эмитит `reasoning_delta`, но не инициирует сохранение; `flush` пишет только `content_text`.
- `on_delta` создаёт debounce-task для каждого чанка плюс отдельный пороговый task; `_flush_lock` сериализует записи, но число task не ограничено. `orchestrator` вызывает `flush()` перед persist, однако не отменяет/ожидает debounce tasks.
- `ChatSocket.sendUserMessage` передаёт только текст, вложения и интеграцию. `send-controller` сбрасывает UI и локальный composer draft до вызова `sendJson`; исключение теряет содержимое.
- Сервер создаёт сообщение в `run_conversation_turn`, после commit шлёт `ack`; `websocket.py` всегда планирует новый turn и не дедуплицирует запросы.
- `Attachment` имеет только `conversation_id` и `message_id`; после каждого хода `delete_pending_for_conversation` очищает все непривязанные вложения беседы. Клиент хранит composer draft только по conversation ID в localStorage.
- Изменения в основной рабочей копии уже есть; реализация должна сохранять их и не откатывать пользовательские изменения.
