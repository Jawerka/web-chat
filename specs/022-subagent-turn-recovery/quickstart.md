# Приёмка: Восстановление запусков субагентов после рестарта

## Предусловия

- Изолированная копия без `.env`, рабочих uploads и generated.
- Временная SQLite; tests под nobody в network namespace.
- Alembic upgrade проверять на disposable PostgreSQL database/copy, не на production до backup.

## Сценарии

1. Миграция добавляет process id на SQLite/PostgreSQL, сохраняет старые terminal records; новая запись получает id.
2. Вставить queued/running старого process id и null legacy rows; recovery помечает их `failed/process_restarted`.
3. Выполнить recovery дважды: вторая итерация не меняет terminal payload, error или timestamp.
4. Объект с сохранёнными artifacts/citations/quotes переживает recovery как partial result.
5. Строка current process остаётся live; строка другого user turn не попадает в current generation status.
6. `connected`, F5 generation status и assistant history различают live current rows и terminal historical rows.
7. Проверить startup recovery выполняется после DB migration и до queue start; LLM/SD не вызываются.

## Проверки

- `ruff check` изменённых Python файлов.
- Targeted pytest: `tests/test_turn_recovery.py`, `tests/test_generation_state.py`, `tests/test_subagent_ui_persist.py`, migration tests.
- На disposable PostgreSQL: `alembic upgrade head`, assertions columns/index and old data retention.
- Перед выпуском: свежий полный backup, rollback source/migration plan, quiescence, `./restart.sh`, read-only `/api/health`.


## Результаты проверок до выпуска — 2026-10-22

- Ruff по изменённым runtime, migration и tests: **All checks passed**.
- Изолированные recovery/generation/UI/WS regressions: **26 passed**; объединённый срез с subagent depth/runner/UI/WS: **50 passed**, одна предупреждающая ошибка event loop при teardown aiosqlite в `test_websocket_cancel_mid_turn`, failures нет.
- SQLite legacy-schema migration idempotent; old terminal row preserved. Recovery дважды: старые/null process rows закрыты, current process и terminal row нетронуты, evidence/citations/trace сохранены.
- Alembic upgrade head проверен на disposable PostgreSQL; terminal row созданная на revision b0 сохранена после aa22bb33cc44; column UUID nullable и index присутствуют. Обе disposable БД удалены.
- WS ack связывает active source user message; live snapshots отфильтрованы по active turn и process identity; terminal historical snapshots проходят.
- Свежий полный backup до выпуска: `/var/backups/web-chat/database/web-chat-db-20261021T222345Z.tar.gz`, 1,027,469,214 bytes, SHA-256 `21fbca6d8f92f1b8ee382366ca7e5d18ee0502079bc30d784eb9905679fe61d9`; manifest `backup_type=full`, PostgreSQL dump + uploads/generated paths verified.
- Pre-022 source rollback snapshot: `/var/backups/web-chat/pre-022-20261022/code/`; SHA manifest проверен; rollback инструкции сохраняют additive migration.
- После `./restart.sh`: app/LLM/SD health=ok, active_generations=0, workers=2/2, busy=0, pending=0; Alembic head `aa22bb33cc44`; process_instance_id column есть; orphan queued/running rows отсутствуют. LLM/SD не перезапускались; коммитов нет; C11 закрыта.
