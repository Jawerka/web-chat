# Модель данных

- `messages.client_message_id`: nullable UUID; уникальность `(conversation_id, client_message_id)` обеспечивает единственность логического user-send. NULL сохраняет поведение старых системных сообщений.
- `attachments.draft_id`: nullable строка/UUID, идентификатор вкладочного composer draft. NULL нужен для совместимости старых загрузок.
- Периодический reasoning хранится в существующем JSON-поле сообщения `content_json.reasoning`; отдельная таблица не нужна.
- Дедупликация выполняется транзакционно перед подготовкой LLM-вызова. Повтор обнаруженного сообщения возвращает `ack` с прежним message ID без запуска второго worker.
