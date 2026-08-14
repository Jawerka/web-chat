# Contract: WebSocket субагентов

JSON-ключи английские. Пояснения русские. Кадры уходят в канал беседы `/ws/{conversation_id}`.

## `subagent_start`

```json
{
  "type": "subagent_start",
  "id": "11111111-1111-1111-1111-111111111111",
  "parent_id": null,
  "role": "image",
  "depth": 1,
  "title": "Генерация изображения"
}
```

`parent_id` — UUID родительского run или `null` у прямого потомка координатора.

## `subagent_progress`

```json
{
  "type": "subagent_progress",
  "id": "11111111-1111-1111-1111-111111111111",
  "stage": "tool",
  "detail": "generate_image"
}
```

`stage`: `llm` | `tool` | `fold`. Не содержит полного промпта/HTML.

## `subagent_done`

```json
{
  "type": "subagent_done",
  "id": "11111111-1111-1111-1111-111111111111",
  "status": "succeeded",
  "summary": "Сгенерировано 1 изображение."
}
```

`status` как в `SubagentResult`.

## Дополнение `progress`

Существующий `type=progress` MAY включать:

```json
{
  "type": "progress",
  "stage": "llm_tools",
  "label": "Субагент: генерация",
  "subagents": [
    {
      "id": "11111111-1111-1111-1111-111111111111",
      "role": "image",
      "status": "running",
      "title": "Генерация изображения"
    }
  ]
}
```

## `connected` / generation_state

К существующим `in_progress`, `streaming_message_id`, `phase` добавляется:

```json
{
  "type": "connected",
  "in_progress": true,
  "subagents": [
    {
      "id": "11111111-1111-1111-1111-111111111111",
      "role": "document",
      "status": "running",
      "title": "Разбор документа",
      "depth": 1
    }
  ]
}
```

Пустой массив, если нет живых run.

## Изображения

Без нового типа: как сейчас `{"type":"image","urls":["http://…/media/asset/…"]}`. Markdown-картинки в тексте ассистента запрещены.

## UI

Клиент MUST показать компактный статус (роль + title/этап). MUST NOT рисовать внутренний диалог worker как пузыри user/assistant. После `connected` с `subagents` при `in_progress` MUST сохранить индикатор хода.
