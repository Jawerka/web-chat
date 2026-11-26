# План: plan.md



Дата: 2026-10-16 · [Спецификация](spec.md). Roadmap T013 → T014 → T015.



## Суть

Планировать удаление исходников через события транзакции SQLAlchemy AsyncSession;

порядок ack/done менять на commit → emit. Сохранить короткие сессии и фоновые title.



## Технический контекст

Python 3.12, SQLAlchemy 2.0 async, FastAPI, PostgreSQL prod / SQLite tests.

Монолит без новых библиотек, сервисов и миграций. Один оператор LAN.

После commit callback удаляет только прочитанную версию файла; rollback и закрытие

сбрасывают очередь удаления. SAVEPOINT commit не считается outer commit.

Отказ filesystem после commit журналируется и не выдаёт запись БД за неуспех.



## Проверка конституции до/после проектирования — PASS

I: spec до app; II: новая фича после принятой 015; III: обычный UX сохраняется;

IV: механизм в services, без SQL в routers и без integrations → api;

V: base64-контракт LLM не меняется; VI: регрессионные fault tests обязательны;

VII: русские docs/docstrings; VIII: без схемных операций, только restart web-chat

после проверенного выпуска, модели не рестартить; IX: один активный цикл.

Неизвестных решений и исключений нет; отдельные исследовательские агенты не нужны.



## Структура

- T013: app/services/committed_media_cleanup.py, media_service.py, media_registry.py,

  tests/test_media_commit_cleanup.py (≤4 файла).

- T014: app/services/agent/orchestrator.py, message_persister.py, tool_call_handler.py,

  tests/test_turn_commit_events.py и узкие обновления старых моков (≤5 файлов).

- T015: tests/test_persistence_fault_matrix.py, отдельный PostgreSQL smoke,

  docs/HANDBOOK.md и артефакты приёмки. Если нужны независимые исправления,

  разделить задачу до расширения scope.



## Выпуск и откат

Проверять SHA текущего source-before.json: message_persister уже содержал чужие

незакоммиченные изменения, их нельзя сбрасывать. Выпуск только изменённых файлов

после targeted/full baseline, UI, свежего backup; сохранить прежние файлы и

штатно перезапустить только web-chat. Откат к этим файлам, БД не меняется.
