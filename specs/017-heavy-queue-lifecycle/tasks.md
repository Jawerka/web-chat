# Задачи 017-heavy-queue-lifecycle



## Этап 1 — Подготовка

- [X] T001 Проверить приёмку 016 и source-before в specs/017-heavy-queue-lifecycle/source-before.json.

- [X] T002 Зафиксировать пределы отмены потока в specs/017-heavy-queue-lifecycle/research.md.



## Этап 2 — US1: живучесть (roadmap T016)

Независимая проверка: после отмены/ошибки следующая job выполняется.

- [X] T003 [US1] Добавить реальные гонки отмены в tests/test_job_queue_liveness.py.

- [X] T004 [US1] Защитить завершение Future и пропуск cancelled job в app/services/job_queue.py.



## Этап 3 — US2: остановка (roadmap T017)

Независимая проверка: deadline выполняется и клиенты не зависают.

- [X] T005 [US2] Добавить deadline/restart сценарии в tests/test_job_queue_shutdown.py.

- [X] T006 [US2] Исправить stop/start и учёт submitted futures в app/services/job_queue.py.



## Этап 4 — US3: диагностика (roadmap T018)

Независимая проверка: snapshot и UI различают idle/busy/queued/lost-worker.

- [X] T007 [US3] Добавить метрики и health-проверки в tests/test_job_queue_health.py и app/services/job_queue.py.

- [X] T008 [US3] Добавить health snapshot/предупреждение в app/services/health_service.py и сводку static/js/health.js.



## Этап 5 — Приёмка

- [X] T009 Выполнить specs/017-heavy-queue-lifecycle/quickstart.md, обновить docs/HANDBOOK.md и docs/audit-progress.md, выпустить проверенный пакет.



## Зависимости и стратегия

T001 → T002 → T003–T004 → T005–T006 → T007–T008 → T009.

US1 — минимальный срез. Параллельность не применяется: один queue state и один исполнитель.
