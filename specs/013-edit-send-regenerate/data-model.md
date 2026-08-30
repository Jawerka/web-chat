# Data model: 013-edit-send-regenerate

Клиентские флаги (не персистятся):

| Поле | Смысл | Жизненный цикл |
|------|--------|----------------|
| `_sendInFlight` | блокировка отправки (006) | `sendMessage` / standalone `runRegenerate`: set в начале, clear в `finally` |
| `nestedFromSend` (opt) | regenerate внутри edit→send | не трогает `_sendInFlight`; родитель — `sendMessage` |
| `editingMessageId` | режим правки | сбрасывается в `_exitMessageEditUi` до regenerate |
| `_regenerating` | идёт regenerate | set перед WS; clear on error/done |

Состояния жеста edit→send:

```text
idle → sendMessage sets _sendInFlight
     → PATCH (REST)
     → UI exit edit, trim tail
     → runRegenerate(nestedFromSend) — lock unchanged
     → preload/socket → startStreaming → WS regenerate
     → sendMessage finally clears _sendInFlight
```

Независимый повторный Send при `_sendInFlight` → no-op в начале `sendMessage`.
