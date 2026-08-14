# Contract: метка субагентов в истории

JSON-ключи английские. Пояснения русские. Контракт **дополняет** выдачу `GET /api/conversations/{conversation_id}/messages`. Кадры WebSocket 007 не изменяются — см. [ws-subagent.md](../../007-llm-subagents/contracts/ws-subagent.md) и [live-badge.md](./live-badge.md).

Схема элемента: [history-subagent-badge.json](./history-subagent-badge.json).

## Endpoint

Существующий `GET /api/conversations/{conversation_id}/messages` (`MessageOut`). Нового URL нет.

После media-enrich система MUST сверить и подмешать запуски хода в `content_json` сообщения ассистента.

## Поля метки (внутри `content_json`)

На **assistant** сообщении:

- `subagents` — массив завершённых запусков хода (постоянная метка). Отсутствует или `[]`, если учёта нет.
- `active_subagents` — только если ход ещё streaming и есть живые run (F5); иначе `[]` или ключ опущен.

На **user** / **tool** сообщениях этих ключей нет (или клиент их игнорирует).

Клиент MUST рисовать постоянную метку только из `subagents` после сверки (канон — БД). MUST NOT строить метку из `content_text`.

## Сверка

Канон: строки `subagent_runs` с `conversation_id` беседы и `source_user_message_id` = user-сообщение хода этого assistant.

| Учёт | Снимок | `content_json.subagents` в ответе |
|------|--------|----------------------------------|
| нет run | любой | нет метки (`[]` / ключ опущен) |
| есть run | пуст | элементы из учёта |
| статус ≠ снимка | есть id | `status` из учёта |
| снимок `succeeded`, учёт не успех | есть id | не `succeeded` |

## Пример ответа (фрагмент assistant)

```json
{
  "id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
  "conversation_id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
  "role": "assistant",
  "content_text": "Готово, изображение в ленте.",
  "content_json": {
    "images": ["http://192.168.88.38:8090/media/asset/cccccccccccccccc-cccc-cccc-cccc-cccccccccccc"],
    "image_asset_ids": ["cccccccccccccccc-cccc-cccc-cccc-cccccccccccc"],
    "subagents": [
      {
        "id": "11111111-1111-1111-1111-111111111111",
        "role": "image",
        "status": "succeeded",
        "title": "Генерация изображения",
        "summary": "Сгенерировано 1 изображение.",
        "depth": 1
      }
    ]
  },
  "created_at": "2026-08-14T18:00:00Z"
}
```

Ход без run, даже если текст «запустил субагента»:

```json
{
  "role": "assistant",
  "content_text": "Запустил субагента и нарисовал закат.",
  "content_json": {
    "images": [],
    "image_asset_ids": []
  }
}
```

В этом ответе MUST NOT быть непустого `subagents`, порождающего метку.

Неуспех:

```json
{
  "id": "11111111-1111-1111-1111-111111111111",
  "role": "document",
  "status": "failed",
  "title": "Разбор документа",
  "summary": "Не удалось извлечь текст.",
  "depth": 1
}
```

## UI истории

Клиент при `load()` MUST для каждого assistant с непустым `subagents` показать компактный список в пузыре (роль, итоговый статус, title или summary). MUST NOT создавать пузыри исполнителя. Пустой список — без рамки метки.
