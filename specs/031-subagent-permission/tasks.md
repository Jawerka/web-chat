# Tasks: Разрешение субагентов в беседе

**Input**: Design documents from `/specs/031-subagent-permission/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/conversations-subagents-enabled.md

**Tests**: обязательны — spec SC-002..SC-007 и constitution VI.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)

## Phase 1: Setup

**Purpose**: Указатель фичи и реестр без правок пакета 015–030.

- [x] T001 Confirm `.specify/feature.json` points to `specs/031-subagent-permission` and registry row exists in `specs/README.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Колонка беседы и REST-контракт. Без этого чекбокс и оркестратор не имеют точки правды.

- [x] T002 Add `subagents_enabled` Boolean NOT NULL default false to `Conversation` in `app/db/models.py`
- [x] T003 Pass `subagents_enabled` through `ConversationRepository.create` and `update` in `app/db/repositories.py` (PATCH None leaves the column)
- [x] T004 Add Alembic revision with `down_revision = c3d4e5f6a7b8` in `alembic/versions/d4e5f6a7b8c9_conversation_subagents_enabled.py`; upgrade sets existing rows false; downgrade drops the column
- [x] T005 Add `subagents_enabled` to `ConversationOut`; optional on `ConversationCreate`, `ConversationUpdate` (`bool | None = None`), and `ConversationFromImageCreate` in `app/api/schemas.py`
- [x] T006 Persist the field in `app/api/conversations.py` create/update and `app/services/conversation_import_service.py` / `app/api/conversation_import.py`; omitted create value is false
- [x] T007 Extend `tests/test_alembic_migrations.py` and add `tests/test_conversation_subagents_enabled.py` for existing rows false, create-without-field false, two conversations independent, PATCH one does not change the other

**Checkpoint**: REST create/GET/PATCH and from-image expose the field; API clients that omit it stay false.

---

## Phase 3: User Story 1 — Запретить делегирование (Priority: P1) MVP

**Goal**: Выключенное разрешение делает делегирование невозможным на сервере.

**Independent Test**: Disabled conversation has no `spawn_subagent` in tools/prompt; a direct call is rejected before slot/progress.

- [x] T008 [US1] Filter `spawn_subagent` in `app/integrations/tool_definitions.py` `tools_for_preset_slug(..., subagents_enabled=True)` when false
- [x] T009 [US1] Snapshot `conversation.subagents_enabled` once in `app/services/agent/orchestrator.py` for the normal turn and regenerate; skip `append_coordinator_delegation` when false; pass the snapshot into preset tools and executor `allowed_tool_names`
- [x] T010 [US1] Add executor snapshot flag defaulting to allowed in `app/integrations/tool_executor.py`; reject `spawn_subagent` in `app/integrations/tools/handlers.py` before progress and `acquire_subagent_slot` when the snapshot is false
- [x] T011 [US1] Cover disabled/enabled tool schema, coordinator suffix, direct reject-before-slot, and regenerate in `tests/test_conversation_subagents_enabled.py`

---

## Phase 4: User Story 2 — Состояние принадлежит беседе (Priority: P1)

**Goal**: Чекбокс у поля ввода показывает и сохраняет состояние открытой беседы.

**Independent Test**: Switch between two conversations; checkbox follows GET; failed PATCH reverts.

- [x] T012 [US2] Add accessible checkbox «Разрешить субагентов» in `templates/chat.html` `composer-input-row` and styles in `static/css/chat-composer.css`
- [x] T013 [US2] Load checkbox from `currentConv.subagents_enabled` on `selectConversation` in `static/js/chat.js`; disable it when no conversation is selected
- [x] T014 [US2] PATCH on toggle; on success keep conversation state; on error revert the checkbox and show the existing chat error in `static/js/chat.js` / `static/js/chat-settings.js` as needed

---

## Phase 5: User Story 3 — Наследование для новых чатов (Priority: P2)

**Goal**: Успешное переключение запоминает браузерное умолчание; новые чаты UI его передают.

**Independent Test**: Toggle on, create via main UI and from-image; neighbor conversations unchanged; omitted API field stays false.

- [x] T015 [US3] Read/write `webchat_subagents_enabled_default` in localStorage; absent key is false
- [x] T016 [US3] Send stored default from `static/js/chat-conversations.js` `create` and `static/js/gallery-common.js` `attachImageToNewChat`

---

## Phase 6: User Story 4 — Снимок уже начатого хода (Priority: P2)

**Goal**: Переключение во время хода не меняет текущий allowlist; следующий запрос читает строку заново.

**Independent Test**: Start turn, PATCH flag, assert in-flight tools unchanged; next turn/regenerate/F5 recovery uses the row.

- [x] T017 [US4] Prove in `tests/test_conversation_subagents_enabled.py` that mutating the conversation row after turn start does not change that turn's tool allowlist or spawn gate
- [x] T018 [US4] Confirm regenerate and a new turn after PATCH re-read `conversation.subagents_enabled` in `app/services/agent/orchestrator.py`

---

## Phase 7: Polish

- [x] T019 Run isolated pytest for this feature plus Ruff on touched Python files
- [ ] T020 Browser-check checkbox, conversation switch, new chat inheritance, failed PATCH revert; do not auto-cancel live tree. 2026-11-25: isolated tests passed and production was already migrated/restarted; in-browser click-through still requires operator login and is not complete.
- [x] T021 HANDBOOK sentence added. Note: production Alembic `d4e5f6a7b8c9` and `./restart.sh` ran before in-browser acceptance (T020 still open).

## Dependencies

- T001 → T002–T007 (foundation)
- T007 → T008–T011 (US1 server gate)
- T007 → T012–T014 (US2 checkbox; can follow US1)
- T014 → T015–T016 (US3 uses the same toggle)
- T009/T010 → T017–T018 (US4 snapshot)
- T011, T017, T018, T016 → T019–T021

## Parallel opportunities

- T008 can start after T007 while T012 markup is drafted
- T015/T016 after T014
- T017 after T010

## MVP

T001–T011: persistence + server gate. Checkbox without the gate is forbidden.

## Independent tests

- US1: disabled spawn rejected before slot
- US2: two conversations, checkbox follows server, failed PATCH reverts
- US3: new chats inherit browser default; omit-field API stays false
- US4: in-flight snapshot; next request uses current row
