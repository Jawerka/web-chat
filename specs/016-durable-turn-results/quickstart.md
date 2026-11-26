# Приёмка quickstart.md



Работать в отдельной копии, nobody, network namespace, синтетическая SQLite.

Никаких production pytest, cleanup или вызовов реальных LLM/SD.



1. T013: test_media_commit_cleanup — ingest обоими API, flush/rollback/commit,

   fail commit, close/reuse session, SAVEPOINT rollback/commit, замена файла,

   ошибка unlink. Исходник сохраняется до durable commit.

2. T014: test_turn_commit_events и соседние orchestrator/regen/tool-limit tests.

   Во время ack/done независимая сессия находит соответствующую запись.

3. T015: матрица ошибок на user/final/partial commit; сохранённое изображение

   переживает ошибку текстового ответа. Повторить транзакционные случаи на новой

   отдельной PostgreSQL audit_smoke; не использовать restored working DB.

4. Целевые 014 и UI Send/Regenerate/Edit+Send/F5 на синтетическом стенде.

5. Полный suite: сравнить с 647 passed / 7 failures, новые падения недопустимы.

6. Свежая копия, SHA исходников, rollback files, выпуск и restart web-chat;

   app/DB/MCP должны быть ok, внешний SD может остаться degraded как в baseline.



Результат приёмки пока не заполнен; отмечать только после выполнения.



## Результат приёмки 2026-10-16 — выполнена

- T013: 16 новых тестов до исправления воспроизвели потерю исходников;
  после исправления media/registry/ingest — 20 passed.
- T014: 6 красных тестов подтвердили ранние события; после исправления
  и добавления anti-loop — 24 passed, включая title/overflow/014.
- T015 SQLite: 29 passed (оба ingest API, commit/rollback/close/savepoint,
  замена файла, unlink error, порядок ack/done, 6 integration failures).
- PostgreSQL: 5 сценариев smoke-persistence на новой web_chat_audit_smoke_016
  прошли: rollback, commit, savepoint, commit failure, независимый ack/done reader.
- Полный изолированный suite: 676 passed, 7 failed, 6 deselected, 50.50s;
  множество оставшихся падений совпадает с 015, новых нет. Статические проверки прошли.
- UI на синтетическом стенде с новой реализацией: Send, Regenerate, Edit+Send,
  изображение без F5 и сохранение после F5 — успешно.
- Выпуск production после свежего backup и проверки source SHA: app/database/MCP/
  LLM ok после штатного restart. SD unavailable, как до изменения.
  Исходные незакоммиченные изменения persister/handler сохранены.
- БД не менялась, модели не перезапускались, коммитов нет.

Следующий roadmap-пункт T016. Подробности и пути копий: docs/audit-progress.md.
