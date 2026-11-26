# План 019-delegation-tool-contract

## Технический контекст
Python asyncio, существующие ToolExecutor/handlers/runner и Pydantic schemas.
T022: llm_model в executor, от orchestrator через spawn handler в runner и его executor.
T023: отдельный allowed_tool_names (None=совместимый standalone, пустой=запрет всего),
заданный из preset_tools и role_tools. Проверка перед SD semaphore и в executor
перед registry. parent_tool_names сохраняет именно матрицу пресета, не смешивается
с ролью general. Запрет возвращается как ToolResult JSON без побочных действий.
T024: строгий JSON-object parse; ошибка становится tool-result и не обрывает ход;
прямая проверка аргументов executor не вызывает .keys до проверки типа.

## Конституция до/после дизайна — PASS
018 принята; spec прежде кода; одна активная фича/исполнитель; LAN-монолит;
мультимодальные URL и слои сохранены; русские docs; тесты в отдельной копии.
Миграций и технологических исключений нет.

## Небольшие срезы
- T022: orchestrator.py, tool_executor.py, tools/handlers.py, subagent/runner.py,
  tests/test_delegation_model.py — 5 файлов.
- T023: orchestrator.py, tool_executor.py, subagent/runner.py, tool_call_handler.py,
  tests/test_tool_permissions.py — 5 файлов.
- T024a: llm_client.py, subagent/runner.py, tool_call_handler.py,
  tool_executor.py (общий формат отказа), tests/test_tool_argument_recovery.py — 5 файлов.
- T024b: tool_schemas.py, tool_executor.py, tests/test_tool_argument_validation.py — 3 файла.
T024 разбит до реализации, чтобы каждый срез оставался небольшим.

## Приёмка/выпуск
Targeted красные/зелёные проверки, полный network-isolated suite (7 известных
падений без новых; 018: 715 passed плюс 3 дополнительных транспортных теста).
Сверка SHA защищает исходные незакоммиченные изменения. Свежая копия перед выпуском,
нет активных генераций при restart; только web-chat. Откат из code checkpoint.

Приёмочный срез T010 (1 тестовый файл): full suite выявил старый сценарий прямого
generate_image в default, где инструмент отсутствует. Для проверки commit faults
выбрать настоящий image_gen preset, не ослабляя assertions durable ack/done/media.
T010 выполняется перед финальной T009. Это адаптация setup к новому контракту US2.
