# Data model: 014-regen-done-images

Клиентские флаги и опции (не персистятся):

| Поле | Смысл | Жизненный цикл |
|------|--------|----------------|
| `_regenerating` | идёт regenerate | set в `runRegenerate` перед WS; clear в `onTurnDone` / ошибке |
| `_awaitingGenerationAck` | ждём ack новой user-отправки (012) | `startStreaming({ expectUserAck: true })` — set; `onAck` / `endStreaming` — clear. Для regenerate **не** set |
| `expectUserAck` | опция старта стрима | default `true` (Send); `false` в `runRegenerate` |
| `assistant_message_id` | id ответа из кадра `done` | источник истины для finalize; не только `streamRow.dataset.messageId` |
| `endStream` | снимать стрим внутри `_completeGenerationUi` | default `true` (reconnect); `false` из `onTurnDone` — снимает `afterReload` |

Состояния завершения regenerate:

```text
runRegenerate → startStreaming({ expectUserAck: false }) → WS regenerate
             → ack (сбрасывает awaitingAck, user-bubble не трогает)
             → assistant_draft / image / …
             → done { assistant_message_id }
             → fast-path если live stream:
                  sync text+images → finalize row(id) → afterReload (sync images + endStreaming)
             → иначе _completeGenerationUi({ assistantMessageId, endStream: false })
                  bind id → sync или loadMessages(force) → retry sync → afterReload
```

Обычный Send: `expectUserAck: true`, `onAck` как в 012, fast-path без исключения regenerate.
