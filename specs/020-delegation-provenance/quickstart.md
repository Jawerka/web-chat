# Приёмка: Доказательства вложенной делегации

## Предусловия

- Изолированная копия `/var/tmp/web-chat-audit-20261016` либо отдельная новая копия проекта без `.env`, production данных и логов.
- Запуск тестов от непривилегированного пользователя с временной SQLite; network namespace без маршрута к рабочим LLM/SD.
- Не запускать pytest в `/root/web-chat`.

## Целевые сценарии

1. Запустить fold tests для документов, web citations, изображений и nested spawn ingestion. Ожидается: evidence поднимаются через два уровня, повторы дедуплицируются без потери provenance.
2. Передать два web результата с совпадающими локальными номерами. Ожидается: итоговый web_sources содержит корректную общую нумерацию; цитаты разрешаются по source_id.
3. Передать legacy result_json только с `quotes` и прежними artifact полями. Ожидается: чтение успешно, текст и доступное происхождение сохранены.
4. Передать rejected/failed tool result и неполную ветку. Ожидается: completeness partial и диагностическая причина, без ложного заявления об успешности.
5. Персистировать ответ с источниками в тестовой БД, прочитать его снова и проверить UI contract на восстановленном JSON.

## Проверки

- `ruff check` только затронутых Python файлов.
- Targeted pytest только в изолированной копии.
- Quickstart ручная UI-приёмка: две ветки, вложенный специалист, источники, F5; внешние модели подменены fake/stub.
- Перед выпуском: свежий backup, SHA файлов, узкий перенос проверенных файлов, `./restart.sh`, read-only `/api/health` и короткий smoke.

## Выполнено 2026-10-22

- Изолированный targeted run: `tests/test_subagent_fold.py`, `tests/test_subagent_fold_web.py`, `tests/test_web_sources_persist.py`, `tests/test_subagent_runner.py`, `tests/test_document_rag.py`, `tests/test_subagent_ui_persist.py` — **48 passed**.
- Ruff по изменённым Python файлам — clean. Проверены nested evidence, citations URL/attachment, повторные folds, одинаковые локальные web IDs, сохранение/перечитывание общего `content_json.web_sources`, legacy payload и partial причины.
- UI contract: `chat-messages.js` строит источники из сохранённого `content_json.web_sources` как при первичной отрисовке, так и после загрузки сообщения; существующий persistence/UI test прошёл.
- Выпуск: штатный `./restart.sh`; app, LLM, SD, PostgreSQL, MCP и WD tagger health = ok; workers 2/2; очереди и активных генераций нет.
