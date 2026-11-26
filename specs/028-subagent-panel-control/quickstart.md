# Quickstart: 028-subagent-panel-control

Изолированные проверки: Ruff, focused pytest для snapshot/status, branch cancel, retry lineage, permission scope и сохранения whole-turn cancellation.

Browser acceptance:
1. Создать дерево глубины два с ветками A и B; раскрыть панель и увидеть parent, role, goal, фактическую model, state и elapsed.
2. Обновить страницу; связи и terminal summaries сохраняются.
3. Отменить A пока B работает; A и потомки cancelled, B продолжает.
4. Retry failed run; новый id и source link, исходная запись неизменна, предупреждение показано, siblings/tools не повторяются.
5. Существующая Stop отменяет весь ход.

PostgreSQL acceptance: Alembic upgrade только на отдельной БД; старые строки читаются.
