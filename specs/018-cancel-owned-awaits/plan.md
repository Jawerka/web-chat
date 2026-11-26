# План 018-cancel-owned-awaits

## Контекст и подход
Python 3.12 asyncio/OpenAI async stream, существующий монолит.
T019: отдельное ожидание cancel_event соревнуется с resolve/create/read;
в finally отменить/дождаться всех временных задач и закрыть полученный stream.
Частичный LLMCompletion возвращается при пользовательской отмене; Task.cancel
пробрасывается после cleanup. Не менять существующую обработку deltas.
T020: finally _complete_or_cancel отменяет/собирает оба дочерних ожидания.
T021: единый finally acquire_subagent_slot завершает все ожидания и возвращает
успешно занятый permit только если он не передан вызывающему коду.

## Конституция до/после дизайна — PASS
Предыдущая 017 принята; спецификация до кода; один активный цикл и исполнитель;
LAN-монолит, без сервисов/зависимостей/БД; слой integrations не импортирует services;
русская документация; текущие мультимодальные контракты сохранены. Исключений нет.

## Небольшие срезы
T019: app/integrations/llm_client.py + tests/test_llm_stream_cancel.py.
T020: app/services/agent/subagent/runner.py + tests/test_subagent_llm_cleanup.py.
T021: app/services/agent/subagent/limits.py + tests/test_subagent_slot_cleanup.py.
В каждом срезе сначала воспроизвести ошибку, затем исправить и проверить соседние тесты.

## Выпуск
Проверки в отдельной копии от nobody без внешней сети; full baseline 695 passed /
7 failed / 6 deselected, новые падения запрещены. Source-before SHA, свежая копия
перед выпуском, узкий перенос, restart только web-chat, health. Откат исходных
файлов из контрольной копии. Обновить handbook/quickstart/audit-progress.
