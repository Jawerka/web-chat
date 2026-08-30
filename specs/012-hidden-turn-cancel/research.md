# Research: 012-hidden-turn-cancel

Связь: resume/F5 и `generation-status` — [001-chat-and-ws](../001-chat-and-ws/spec.md); отмена хода — [002-agent-and-tools](../002-agent-and-tools/spec.md). Маркеров `[NEEDS CLARIFICATION]` нет. Диагноз: план `скрытая_отмена_хода` (подтверждён владельцем).

## 1. Ложное «ход закончен» на клиенте

**Decision**: Не вызывать `_completeGenerationUi` из `_syncActiveConversationFromServer` / `_syncAfterReconnect`, если жив оптимистичный стрим без серверного `ack`: `_awaitingGenerationAck`, `_pendingSendAttempt` или `[data-pending-send]`. Счётчик эпохи: инкремент при `startStreaming`; статус, чей fetch начат со старой эпохой, не закрывает UI.

**Rationale**: Тик каждые 3.5 с и `visibilitychange` ждут HTTP `generation-status`. Между `startStreaming` и `try_start_turn` статус `in_progress: false`. После `await` клиент видит свежий `streaming === true` и устаревший `false` → молчаливый complete, тоста нет.

**Alternatives considered**:

- Не ставить `streaming` до `ack` — вернёт задержку waiting-пузыря и сломает оптимистичный UX 006.
- Серверный debounce `in_progress` — не закрывает TOCTOU на клиенте и меняет контракт статуса.

## 2. Reconnect и force reload

**Decision**: `_syncAfterReconnect` только из `onOpen`. `loadMessages({ force: true })` после `replaceChildren` возвращает в DOM неотправленные `[data-pending-send]` (и temp waiting-строку стрима), если попытка ещё не подтверждена.

**Rationale**: `onReconnecting` зовёт sync при мёртвом сокете: кадр `user_message` мог не дойти, статус `false`, force-reload стирает pending. Обрыв WS серверный ход не отменяет.

**Alternatives considered**: Повторная отправка кадра при reconnect — риск дубля хода; вне скоупа.

## 3. JobCancelled как успешный tool

**Decision**: В SD-ветках `ToolExecutor` поднимать `TurnCancelled` вместо `ToolResult(content="Генерация отменена")`. В `execute_single_tool_call` и worker-tools субагента пробрасывать `TurnCancelled`, не ловить как `Exception` → «Ошибка инструмента».

**Rationale**: Иначе LLM продолжает ход текстом без картинки; пользователь видит «ответ есть, генерации нет». WS `error code=cancelled` уже показывает тост.

**Alternatives considered**: Оставлять ToolResult и учить промпт не продолжать — модель всё равно может ответить; исключение хода однозначнее.
