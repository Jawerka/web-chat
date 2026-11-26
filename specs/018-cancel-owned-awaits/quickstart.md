# Приёмка 018-cancel-owned-awaits

1. T019: blocked resolve/create/read, pre-cancel, partial text/reasoning/tools,
   внешняя отмена и ошибка callback; close и отсутствие pending задач.
2. T020: timeout, Task.cancel, cancel_event, normal/error; mock request finally завершён.
3. T021: blocked Task.cancel, timeout/event, release+cancel race, normal/zero timeout;
   точная ёмкость semaphore и отсутствие pending задач.
4. Соседние LLM/recovery/subagent тесты и full suite без новых падений.
5. Обновить handbook, свежая копия, source SHA, узкий выпуск/restart и health.

Результат приёмки пока не заполнен.


## Результат приёмки 2026-10-16 — выполнена

- T019: сначала 8 failed; после исправления 12 passed вместе с reasoning.
  Дополнительно проверены отмена одновременно с созданием ответа и настоящий
  OpenAI SDK/httpx SSE-транспорт без сети: HTTP response закрывается.
- T020: до исправления timeout и Task.cancel оставляли запрос (2 failed / 3 passed);
  после cleanup обеих дочерних задач — 17 passed с T019/reasoning.
- T021: до исправления Task.cancel/release-cancel теряли permit (2 failed / 5 passed);
  после cleanup точная ёмкость сохранена. Итоговые целевые проверки — 32 passed, 1.30s.
- Полный network-isolated suite: 715 passed, 7 failed, 6 deselected, 46.38s.
  Семь прежних падений совпадают с 017; новых падений и setup/teardown errors нет.
  Три дополнительные транспортные проверки выполнены после full без изменений runtime.
- Перед выпуском дождались отсутствия активной генерации. Создан свежий backup,
  сверены исходные SHA, выполнен узкий выпуск и штатный restart web-chat.
  Состояние сервисов после выпуска записано ниже; внешние модели не перезапускались.
- Частичные text/reasoning/tool calls сохраняются; внешняя Task.cancel пробрасывается
  после очистки. Закрытие транспорта не гарантирует остановку вычислений на удалённой модели.
- БД не менялась, внешние модели не перезапускались, коммитов нет.

Следующий roadmap-пункт T022: выбранная модель по всей цепочке делегации.

Состояние после выпуска: {"app": "ok", "llm": "ok", "sd": "ok", "database": "ok", "mcp": "ok", "wd_tagger": "ok"}.
