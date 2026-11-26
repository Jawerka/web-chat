# Задачи: Полное удаление функциональности субагентов

**Input**: Документы из specs/032-remove-subagents/
**Prerequisites**: spec.md, plan.md, research.md, data-model.md, contracts/removed-subagent-surfaces.md, quickstart.md
**Tests**: обязательны по Constitution VI, выполнять только на изолированной БД.

## Phase 1: Setup

**Purpose**: зарегистрировать удаление и явно сохранить статус незакрытой 031.

- [x] T001 Обновить specs/README.md: отметить 031 superseded до браузерной приёмки и добавить 032 как активную фичу удаления.
- [x] T002 [P] Зафиксировать поведение старых WS/MCP клиентов и архивирования в tests/test_subagents_removed.py.

## Phase 2: Foundational

**Purpose**: сохранить архивные строки и выделить общие helpers до удаления пакета.

- [x] T003 Добавить Alembic миграцию после d4e5f6a7b8c9: переименовать subagent_runs в subagent_runs_archive и удалить conversations.subagents_enabled; downgrade восстанавливает таблицу/колонку.
- [x] T004 Добавить идемпотентный SQLite startup migration для архивирования subagent_runs; не читать и не удалять данные.
- [x] T005 Вынести document-search compaction и web-source helpers из app/services/agent/subagent/folding.py в общий app/services/agent/tool_result_helpers.py; сохранить direct web_search и document search.

## Phase 3: User Story 1 — Запретить запуск через чат и MCP (Priority: P1)

**Independent Test**: В tool schemas и MCP list tools нет запуска субагентов; прежнее имя отклоняется без run, slot или tool side effect.

- [x] T006 [P] [US1] Добавить regression checks для отсутствующего spawn tool, безопасного legacy вызова и отсутствия новых строк в tests/test_subagents_removed.py.
- [x] T007 [US1] Удалить spawn_subagent из app/integrations/tool_definitions.py, app/integrations/tool_schemas.py и app/integrations/tools/handlers.py; удалить связанные tool executor поля/методы из app/integrations/tool_executor.py.
- [x] T008 [US1] Удалить MCP spawn_subagent registration и worker-only fetch_url из app/integrations/mcp_server.py; сохранить web_search, document и SD tools.
- [x] T009 [US1] Удалить WS cancel/retry controls и subagent event types из app/api/websocket.py; старые сообщения должны попасть в стандартный unsupported-message путь.
- [x] T010 [US1] Удалить SubagentRunner, roles, scheduling, limits, status, control, snapshot, web-only fetch and SSRF runtime modules из app/services/agent/subagent/; перенести web_search_query в app/services/web_search_service.py.
- [x] T011 [US1] Удалить subagent scheduling/budget/context fields из app/services/agent/orchestrator.py, turn_context.py, conversation_tool_state.py, tool_call_handler.py и history_builder.py.
- [x] T012 [US1] Удалить subagent-specific config из app/config.py и .env.example; поиск по runtime app не должен находить исполняемый subagent entry point.

## Phase 4: User Story 2 — Убрать связанные элементы чата и API (Priority: P1)

**Independent Test**: В composer, history, GET messages и generation status нет управления/дерева; старые беседы и история открываются.

- [x] T013 [P] [US2] Удалить subagents_enabled из API схем и create/PATCH/from-image paths в app/api/schemas.py, app/api/conversations.py, app/api/conversation_import.py и app/services/conversation_import_service.py.
- [x] T014 [US2] Удалить чекбокс и preference plumbing из templates/chat.html, static/css/chat-composer.css, static/js/chat.js, static/js/chat-conversations.js, static/js/gallery-common.js и static/js/storage-migrate.js.
- [x] T015 [US2] Удалить tree render/cancel/retry UI и события из static/js/chat-messages.js, chat-ws.js, chat-labels.js, static/css/chat-messages.css и шаблонов; обновить static JS tests.
- [x] T016 [US2] Удалить tree snapshots и recovery из app/services/generation_state.py, app/api/ws_events.py, app/services/streaming_draft.py, app/services/message_builder.py и app/services/agent/message_persister.py.
- [x] T017 [US2] Удалить subagent tree из app/api/messages.py и публичной сериализации; фильтровать старые subagents/active_subagents ключи из message content_json без изменения хранимой истории.
- [x] T018 [US2] Удалить SubagentRun ORM/repository mapping из app/db/models.py и app/db/repositories.py после архивной миграции; проверить, что приложение не обращается к архивной таблице.

## Phase 5: User Story 3 — Сохранить историю и самостоятельные инструменты (Priority: P1)

**Independent Test**: Миграция сохраняет число строк архива; web_search, document search, image tools и оставшиеся MCP инструменты остаются доступны.

- [x] T019 [P] [US3] Добавить изолированные проверки PostgreSQL/SQLite миграции и сохранения архивных строк в tests/test_alembic_migrations.py и tests/test_subagents_removed.py.
- [x] T020 [US3] Обновить README.md, docs/HANDBOOK.md, docs/Sys-prompt.md, deploy/DEPLOY.md и активные API docs; исторические specs 007–031 не переписывать.
- [x] T021 [US3] Удалить subagent-only tests/evaluations и обновить cross-feature тесты, сохранив проверки web search, document, tool permissions, turn recovery и MCP.
- [x] T022 [US3] Удалить таблицу лимитов и browser preference из UI/config, удалить неиспользуемые frontend keys и очистить все active runtime references.
- [x] T023 [US3] Изолированный набор: 709 passed, 2 skipped, 7 deselected; Ruff clean. PostgreSQL: 4 passed, включая upgrade/downgrade с сохранением архива.
- [x] T024 [US3] Production backup verified: data/backups/database/web-chat-db-20261125T160643Z.tar.gz (SHA-256 4bb07802ea975e4e0c39bad7e86e96b999a8dc9af4bf3f9a5eb60425bfcc6036). Alembic f7b8c9d0e1f2 applied after stopping only web-chat; 4 rows archived, 0 active, old table and conversation flag absent. web-chat restarted; health OK; live MCP list has 7 direct tools, no spawn/fetch.
- [x] T025 [US3] Браузерная приёмка 2026-11-26 пройдена на отдельном экземпляре с временной SQLite и mock LLM/search: старая и новая беседы, отправка, regenerate, F5, прямой web_search с источником; элементов субагентов нет. Рабочая авторизация не изменялась.

## Dependencies

T001–T005 → T006–T018 → T019–T023 → T024 → T025.

T005 предшествует удалению subagent package, потому что shared web/document helpers должны остаться рабочими. T003/T004 предшествуют удалению ORM. T006/T019 являются блокирующими проверками удаления.

## Parallel opportunities

T002 и T003/T004 могут готовиться независимо после подтверждения схемы; UI/API cleanup и MCP cleanup затрагивают разные файлы после удаления контрактов. На этом стенде выполнять последовательно из-за общей грязной рабочей копии.

## Итоговая приёмка 2026-11-26

Все T001–T025 завершены. Проверки выполнены в отдельной копии без .env,
с временными SQLite и отдельным PostgreSQL на порту 18094. Полный набор
в отдельном network namespace: 709 passed, 2 skipped, 7 deselected; Ruff clean.
PostgreSQL migrations: 4 passed. UI: новая/старая беседа, ответ, regenerate,
F5 и прямой web_search с раскрываемым источником прошли с mock-интеграциями.
Исправлена фильтрация старого дерева при явном content_json override.
Полный production выпуск исходного удаления выполнен ранее, 25 ноября;
корректирующий пакет и конфигурация выпускаются после общей приёмки maintenance.
