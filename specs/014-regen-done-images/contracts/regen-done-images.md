# Contract: regen-done-images (014)

JSON-ключи и WS-типы — английские. Пояснения — русские.

## 1. startStreaming

`WebChatStreaming.startStreaming(app, options?)`

| options.expectUserAck | Поведение |
|-----------------------|-----------|
| `true` (default) | `app._awaitingGenerationAck = true` — обычный Send |
| `false` | флаг **не** ставить — regenerate |

`ChatApp.startStreaming(opts)` прокидывает `opts` в контроллер.

`runRegenerate` MUST вызвать `app.startStreaming({ expectUserAck: false })`.

## 2. onAck во время regenerate

```text
onAck(msg):
  if _regenerating:
    _awaitingGenerationAck = false
    return          # не трогать user-bubble / pendingSend
  # иначе поведение 012 без изменений
```

## 3. onTurnDone — fast-path

Условие fast-path:

```text
assistantMessageId && hasLiveStream
```

MUST NOT исключать regenerate (`hadRegenerate` не блокирует ветку).

Fast-path: `_syncFinalAssistantText` → `_finalizeStreamRow(assistantMessageId)` → `afterReload`.

`afterReload` MUST: `_syncAssistantImagesToDom(assistantMessageId)` (с retry), затем **один** `endStreaming()`.

## 4. _completeGenerationUi (медленный путь)

Сигнатура: `_completeGenerationUi({ preserveScroll, assistantMessageId, endStream })`.

| Параметр | Default | Смысл |
|----------|---------|--------|
| `assistantMessageId` | `null` | id из `done`; иначе `streamRow.dataset.messageId` |
| `endStream` | `true` | `false` из `onTurnDone` — `endStreaming` делает `afterReload` |

Перед reload/sync MUST `_ensureStreamBoundToMessageId(messageId)`, если id известен.

Если live-stream нет — `loadMessages` с `force: true` при известном `messageId`.

## 5. _syncAssistantImagesToDom retry

Если GET сообщения не вернул URL изображений и `retries > 0`: пауза 150–250 мс, повтор. Из `afterReload` / медленного пути: `retries` 1 или 2.

## 6. Вне контура

- WS типы `regenerate` / `done` / `image` / `ack` — без изменений payload.
- 012: обычный Send по-прежнему ставит awaitingAck.
- 013: lock, `nestedFromSend`, skip-журнал — без изменений.
- Orchestrator: порядок `emit(done)` → `commit` не менять в 014.
