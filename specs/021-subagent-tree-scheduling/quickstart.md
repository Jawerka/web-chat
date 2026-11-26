# Приёмка: Планирование дерева субагентов

## Предусловия

- Изолированная копия без `.env`, данных и production доступов.
- Запуск от nobody, temporary SQLite, отдельный network namespace.
- Mocks блокируются asyncio Events; внешние LLM/SD не вызываются.

## Сценарии

1. Два general worker занимают оба compute permits, одновременно spawn specialists; родители suspend leases, оба specialists завершаются, родители reacquire.
2. Отмена или истечение deadline между suspend/reacquire; итоговое число permits совпадает с начальным, нет pending tasks.
3. Run/live/tool budgets исчерпываются на разных уровнях; следующий handler side effect не вызывается, в fold есть точная причина, предыдущий partial result сохранён.
4. Соседняя ветка успешно заканчивает работу после ошибки второй ветки.
5. Два SD requests достигают critical section; одновременно active не больше одного.

## Проверки

- `ruff check` изменённых Python файлов.
- Targeted pytest для subagent depth/runner, shared budget и parallel tools.
- Быстрый случай штатной standalone/MCP делегации сохраняет legacy формат и существующий run timeout.
- Перед выпуском: source SHA, fresh full backup, quiescence, штатный `./restart.sh`, read-only `/api/health`.


## Результаты приёмки и выпуска — 2026-10-22

- Изолированная копия без `.env`, запуск от nobody, временная SQLite и network namespace.
- Ruff по изменённым runtime и test-файлам: **All checks passed**.
- Дерево/бюджеты/depth/runner: **36 passed**; SD serialization отдельно: **1 passed**. Внешние LLM/SD не вызывались.
- Два родителя при двух compute permits завершили обе цепочки general → specialist; отдельно ошибка одного специалиста не помешала соседнему. После завершения live counter = 0, permits не утекли.
- Pre-021 source snapshot и SHA manifest: `/var/backups/web-chat/pre-021-20261022/code/`.
- Свежий полный архив PostgreSQL/uploads/generated: `/var/backups/web-chat/database/web-chat-db-20261021T221048Z.tar.gz`, 1,027,469,191 bytes, SHA-256 `ee18bd3237a1c2065e32620680636d29a88ed24908039194233dfb11473ad6b2`; manifest и содержимое tar проверены.
- После `./restart.sh`: web-chat и cleanup timer active; health status/LLM/SD = ok, active_generations=0, workers=2/2, busy=0, pending=0. Внешние LLM/SD не перезапускались. Коммитов нет. C10 закрыта.
