# Исследование: разрешение субагентов в беседе

## Решения

- Decision: хранить разрешение в строке беседы, а предпочтение новых чатов — в `localStorage`.
  Rationale: spec требует независимости уже созданных бесед и браузерной привязки умолчания; отдельная пользовательская таблица синхронизировала бы устройства, что явно не нужно сейчас.
  Alternatives considered: серверный user preference; только UI без колонки.

- Decision: API без поля создаёт беседу с `false`.
  Rationale: внешние клиенты (booru, MCP) не знают о флаге; безопасное значение совпадает с миграцией существующих строк.
  Alternatives considered: наследовать серверное умолчание оператора.

- Decision: снимать `spawn_subagent` из schema и не добавлять `append_coordinator_delegation`, плюс отказ в `ToolExecutor`/`handle_spawn_subagent`.
  Rationale: одного промпта недостаточно; модель может запросить инструмент из старого контекста.
  Alternatives considered: только промпт; только UI checkbox.

- Decision: снимок разрешения на старте хода; MCP и вложенный spawn по умолчанию разрешены.
  Rationale: FR-012 фиксирует текущий ход. Вложенные субагенты этого хода наследуют `allowed_tool_names` снимка. MCP собирает `ToolExecutor` без веб-флага и должен считать делегирование разрешённым (FR-015).

- Decision: выключение чекбокса не вызывает cancel дерева.
  Rationale: FR-013; панель 028 уже даёт выборочную отмену.
  Alternatives considered: автоотмена live runs.

## Найденные факты

- `Conversation` не имеет флага делегирования; create принимает title/preset/owner/draft.
- `PRESET_TOOL_NAMES` включает `spawn_subagent` у default/image_gen/img2img/document_analysis.
- `append_coordinator_delegation` вызывается в обычном ходе и regenerate безусловно.
- `ToolExecutor.run` уже возвращает `tool_not_allowed` до registry, если имени нет в `allowed_tool_names`.
- `handle_spawn_subagent` эмитит progress и берёт слот до проверки «веб-чат выключил делегирование».
- UI create: `static/js/chat-conversations.js`; from-image: `static/js/gallery-common.js`.
- Composer: `templates/chat.html` `composer-input-row`; настройки UI уже используют `localStorage` в `chat-settings.js`.
- Alembic head: `c3d4e5f6a7b8_subagent_tree_controls.py`.

## Ограничения

- Без отдельного сервиса, брокера и синхронизации между браузерами.
- Не менять MCP `:8091` spawn_subagent.
- Не удалять/отменять live tree автоматически.
- Не коммитить и не переписывать незакоммиченный пакет 015–030.
