# Проверка пакета 023

Тесты покрывают reasoning flush и shutdown, идемпотентный client message ID, восстановление отправки, и изоляцию pending-вложений двух draft ID.

Перед выпуском: изолированная копия без `.env`, Ruff + выбранные pytest; Alembic upgrade и проверка SQLite migration; полная резервная копия; restart только web-chat; проверка `/api/health`.

## Результаты текущей проверки (2026-10-22)

- Изолированная копия без `.env`, тесты от `nobody`, временная SQLite, network namespace.
- Ruff: чисто по затронутым Python/тестовым/Alembic-файлам.
- Node syntax: `chat-ws.js`, `chat-composer.js`, `send-controller.js`, `chat.js` — без ошибок.
- Целевые тесты: **28 passed** (stream draft/reasoning/flush, attachment ownership/API scope, WebSocket duplicate ack, orchestrator, legacy SQLite migration, SQLite init).
- Полный `test_alembic_upgrade_creates_tables` не проходит на существующей ревизии `c1d2e3f4a5b6` из-за SQLite `ALTER CONSTRAINT`; падение происходит до новой ревизии. Legacy SQLite helper и `init_db` прошли.
- C12 пройдена в изолированном staging с отдельной PostgreSQL и loopback mocks: composer сохранил текст после отказа WS handshake и F5; reasoning сохранился после F5; две вкладки одновременно держали разные pending-вложения (c12-red.png и c12-blue.png).
- Перед выпуском созданы и проверены полный backup БД/медиа и архив рабочего дерева с SHA-256 и инструкциями отката; .env и runtime data в снимок исходников не вошли.
- 2026-10-22 выполнен штатный restart web-chat; read-only health после запуска: ok, app/LLM/SD/PostgreSQL/MCP/WD14 ok, active turns 0, очередь 0, workers 2/2.
- Временный staging, тестовая БД/роль и mocks удалены. Реальные LLM/SD не перезапускались; коммита нет.
