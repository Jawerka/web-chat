# Contract: edit-send-regenerate (013)

JSON-ключи и WS-типы — английские. Пояснения — русские.

## 1. Edit + Send (user message)

Поток клиента при `editingMessageId` и role `user`:

1. `sendMessage`: синхронно `_sendInFlight = true`.
2. REST `PATCH /api/conversations/{id}/messages/{message_id}` с `content_text`, опционально `attachment_ids`.
3. Обновить пузырь в DOM; удалить хвост после user-row.
4. `runRegenerate(message_id, { nestedFromSend: true })`.
5. `sendMessage` `finally`: `_sendInFlight = false`.

MUST: после успешного PATCH шаг 4 не пропускается из‑за `_sendInFlight` того же жеста.

## 2. runRegenerate lock

| Условие | Поведение |
|---------|-----------|
| `streaming` / `!socket` / `_preloadingModels` | return + журнал «Перегенерация пропущена: …» |
| `_sendInFlight && !nestedFromSend` | return + журнал «… отправка уже идёт» |
| `nestedFromSend` | MUST NOT set/clear `_sendInFlight` |
| standalone regenerate | set/clear `_sendInFlight` как в 006 |

## 3. Журнал (клиент)

| Событие | Строка (пример) |
|---------|------------------|
| PATCH ok | `Редактирование user {id}` |
| regenerate start | `Перегенерация user {id}` |
| skip | `Перегенерация пропущена: …` |

## 4. Вне контура

- REST PATCH schema — без изменений.
- WS `regenerate` payload — без изменений.
- Assistant edit — только PATCH, без regenerate.
- 012 sync/ack guards — без изменений.
