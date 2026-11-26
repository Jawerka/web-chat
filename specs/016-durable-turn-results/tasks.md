# Задачи tasks.md



## Этап 1 — Подготовка

- [X] T001 Проверить завершение 015 и source baseline в specs/tasks.md/source-before.json.

- [X] T002 Зафиксировать границы транзакций в specs/tasks.md/research.md.



## Этап 2 — US1: исходники (roadmap T013)

Независимая проверка: rollback не удаляет исходник, outer commit сохраняет и убирает временные файлы.

- [X] T003 [US1] Добавить сбои и savepoint-сценарии в tests/test_media_commit_cleanup.py.

- [X] T004 [US1] Ввести очередь удаления в app/services/committed_media_cleanup.py.

- [X] T005 [US1] Подключить её в app/services/media_service.py и app/services/media_registry.py.



## Этап 3 — US2: подтверждения (roadmap T014)

Независимая проверка: данные видны другому читателю во время ack/done.

- [X] T006 [US2] Добавить проверки порядка событий в tests/test_turn_commit_events.py.

- [X] T007 [US2] Исправить ack и done в app/services/agent/orchestrator.py и app/services/agent/message_persister.py, app/services/agent/tool_call_handler.py.



## Этап 4 — US3: матрица (roadmap T015)

Независимая проверка: контролируемые failures на всех рубежах и на PostgreSQL не теряют исходники/не дают ложного успеха.

- [X] T008 [US3] Добавить матрицу SQLite и отдельный PostgreSQL smoke в tests/test_persistence_fault_matrix.py и scripts/smoke-persistence.py.



## Этап 5 — Приёмка и выпуск

- [X] T009 Обновить docs/HANDBOOK.md и выполнить specs/tasks.md/quickstart.md с записью в docs/audit-progress.md.



## Зависимости и стратегия

T001 → T002 → T003–T005 → T006–T007 → T008 → T009.

US1 — минимальный срез, затем US2, затем matrix. Каждый срез включает проверки.

Параллельное выполнение не применяется: одна общая модель транзакций и один исполнитель.
