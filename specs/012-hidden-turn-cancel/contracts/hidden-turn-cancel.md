# Контракт: скрытая отмена хода

Новых REST/WS кадров нет. Поведенческий контракт клиента и пути отмены SD.

## Клиент: idle-complete

- `_syncActiveConversationFromServer` и `_syncAfterReconnect` MUST NOT вызывать `_completeGenerationUi`, если `_hasUnackedOptimisticSend()` истинен (`_awaitingGenerationAck` или `_pendingSendAttempt` или `[data-pending-send="1"]`).
- Fetch `generation-status`, начатый при эпохе N, MUST NOT закрывать UI, если к моменту ответа эпоха уже N+1.
- `_syncAfterReconnect` вызывается из `onOpen`, не из `onReconnecting`.
- `loadMessages` с `force: true` после полной замены DOM MUST вернуть неотправленный user-пузырь, если попытка ещё не подтверждена.

## Сервер: отмена SD

- `JobCancelled` в `img2img` / `_run_sd_image_tool` → `TurnCancelled`, не `ToolResult` с текстом «Генерация отменена».
- `execute_single_tool_call` и worker-tools субагента пробрасывают `TurnCancelled`.
