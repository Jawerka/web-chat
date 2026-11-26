# Задачи 018-cancel-owned-awaits

## Подготовка
- [X] T001 Проверить приёмку 017 и source-before.json.
- [X] T002 Зафиксировать контракты владения задачами и permit в research.md.
## US1 — roadmap T019
- [X] T003 [US1] Воспроизвести отмену молчащего stream в tests/test_llm_stream_cancel.py.
- [X] T004 [US1] Исправить ожидания и закрытие в app/integrations/llm_client.py.
## US2 — roadmap T020
- [X] T005 [US2] Воспроизвести внешнюю отмену в tests/test_subagent_llm_cleanup.py.
- [X] T006 [US2] Гарантировать cleanup в app/services/agent/subagent/runner.py.
## US3 — roadmap T021
- [X] T007 [US3] Проверить гонки permit в tests/test_subagent_slot_cleanup.py.
- [X] T008 [US3] Исправить cleanup в app/services/agent/subagent/limits.py.
## Приёмка
- [X] T009 Выполнить quickstart.md, записать результаты и выпустить пакет.

Зависимости: T001 → T002 → T003–T004 → T005–T006 → T007–T008 → T009.
Один исполнитель; US1 — минимальный независимый срез.
