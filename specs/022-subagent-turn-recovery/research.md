# Research: Восстановление запусков субагентов после рестарта

## Решения

1. **Turn identity** — `source_user_message_id` уже обязателен, FK на user message и используется для группировки snapshots по ходу. Отдельный `turn_id` повторил бы тот же UUID и создавал рассинхрон; поле не добавляем.
2. **Process identity** — случайный UUID создаётся один раз для каждого app process. `SubagentRun.process_instance_id` — nullable UUID ради совместимости старых строк.
3. **Orphan outcome** — `failed` + error `process_restarted`, а не cancelled/succeeded: после рестарта неизвестно, завершился ли внешний tool side effect. Никакого auto retry.
4. **Partial preservation** — существующие `result_json`/`trace_json` остаются, JSON result получает `completeness=partial` и warning `process_restarted`; отсутствующий JSON не создаётся как фиктивный успешный fold.
5. **Migration split** — Alembic revision для PostgreSQL; `run_sqlite_migrations` добавляет колонку при её отсутствии и индекс при отсутствии.
6. **Startup order** — recovery сразу после `init_db`, до `heavy_job_queue.start`, MCP background, retention и запроса health.
7. **Active turn filter** — active-turn ID регистрируется от WS `ack.user_message_id`, очищается при done background task; generation snapshots требуют и этот ID, и process UUID. Reconnect сам по себе не продлевает ход.
8. **Historical UI** — существующая terminal snapshot reconciliation остаётся привязана к user message и не фильтруется process ID.

## Отклонённые альтернативы

- Переводить orphan в `cancelled`: это приписывает операторскую отмену системному restart.
- Оставлять `running` и прятать только из UI: REST/DB продолжит считать его живым, повторный recovery и диагностика останутся неоднозначными.
- Возобновлять SD/LLM из trace: неизвестно, был ли side effect принят внешним сервисом; повтор может породить дубликат.
- Добавить отдельный turn table/turn UUID: текущая связь с исходной user репликой уже однозначна.
- Применять PostgreSQL `ALTER TABLE` вне Alembic: запрещено проектным планом и плохо откатывается.
