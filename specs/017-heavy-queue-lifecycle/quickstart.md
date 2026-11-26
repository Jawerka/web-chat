# Приёмка 017-heavy-queue-lifecycle



Выполнять в отдельной копии от nobody, network namespace, без production pytest.



1. T016: job_queue_liveness + прежний test_job_queue. Отмена queued/running клиента

   с/без cancel_event и ошибка fn; следующая job выполняется. Все thread gates в finally.

2. T017: running без queued и running+queued; stop(0), stop(0.05), обычный drain,

   отказ новых jobs, повторный stop/start, запрет старта поверх работающего потока.

3. T018: idle/busy/queued/aged/lost-worker snapshot и health response; warning при

   потере worker. В браузере /health видны live/configured, busy/pending/age.

4. Targeted shutdown/tool_executor/agent, UI Send/Regenerate/Edit+Send/F5.

5. Full suite: исходно 676 passed / 7 failed / 6 deselected; новых падений нет.

6. Свежая копия, SHA и rollback files, узкий выпуск, restart web-chat; health/HTTP.



Результат приёмки пока не заполнен.



## Результат приёмки 2026-10-16 — выполнена

- T016: 6 новых сценариев отмены queued/running и исключения fn; вместе с прежними — 9 passed.
- T017: 7 новых сценариев deadline/drain/restart; совместно — 18 passed.
- T018: 6 новых health-сценариев; целевые проверки — 29 passed.
- Полный suite в network namespace: 695 passed, 7 failed, 6 deselected, 51.54s.
  Новых падений и setup/teardown errors нет; семь прежних сбоев совпадают с 016.
  Тестовая очередь изолирована на тест и завершается до закрытия его event loop.
- UI: Send/Regenerate/Edit+Send/F5 на синтетическом стенде проверены;
  /health показывает обработчиков 2/2, занятые/ожидающие задачи и возраст очереди.
- Свежий backup, source SHA, узкий выпуск и штатный restart выполнены.
  app/database/MCP/LLM ok, внешний SD unavailable как до выпуска.
- Уже исполняющийся Python-поток принудительно не уничтожается. До его завершения
  повторный start очереди отклоняется, чтобы не обходить предел параллельности.

Следующий roadmap-пункт T019: отмена молчащего LLM stream.
