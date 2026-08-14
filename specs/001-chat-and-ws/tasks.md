# Tasks: Чат и WebSocket (as-is)

**Input**: `/specs/001-chat-and-ws/`

**Tests**: не запрошены. Implement = сверка docs с кодом, без правок `app/`/`static/`.

## Phase 1: Setup

- [x] T001 Каталог `specs/001-chat-and-ws/` и указатель `.specify/feature.json`

## Phase 2: Foundational

- [x] T002 Зафиксировать страницы и REST в `specs/001-chat-and-ws/contracts/chat-ws.md`
- [x] T003 Зафиксировать сущности в `specs/001-chat-and-ws/data-model.md`

## Phase 3: User Story 1 - Переписка (P1)

- [x] T004 [US1] Описать WS события и resume в `contracts/chat-ws.md` и `contracts/ws-connected.json`
- [x] T005 [US1] Сверить `app/api/websocket.py` / `ws_events.py` со спекой (read-only)

## Phase 4: User Story 2 - Пресеты и composer (P1)

- [x] T006 [US2] Описать пресеты и `/macros` в spec.md и contracts
- [x] T007 [US2] Сверить `app/api/presets.py` и `app/api/prompt_macros.py` (read-only)

## Phase 5: User Story 3 - Управление беседами (P2)

- [x] T008 [US3] Описать корзину, export, search в contracts
- [x] T009 [US3] Сверить `app/api/conversations.py` (read-only)

## Phase 6: Polish

- [x] T010 Прогнать `quickstart.md` (GET `/` 200 или 302; health JSON)
- [x] T011 Status Implemented в `spec.md`

## Dependencies

Foundational → US1 → US2 → US3 → Polish. Координатор не нужен.
