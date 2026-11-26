# Контракт REST: subagents_enabled

Поле JSON: `subagents_enabled` (boolean). Имена полей на английском.

## Чтение

`GET /api/conversations` и `GET /api/conversations/{id}` (и производные Out-схемы беседы) включают `subagents_enabled`.

Пример:

```json
{
  "id": "00000000-0000-0000-0000-000000000001",
  "title": "Новая беседа",
  "preset_id": "00000000-0000-0000-0000-000000000002",
  "subagents_enabled": false
}
```

## Создание

`POST /api/conversations` принимает опциональный `subagents_enabled`. Отсутствие поля → `false`.

`POST /api/conversations/from-image` принимает то же опциональное поле; отсутствие → `false`. Ответ from-image SHOULD включать поле, если клиент UI читает его сразу; канон после создания — GET беседы.

## Обновление

`PATCH /api/conversations/{id}` принимает опциональный `subagents_enabled`. Отсутствие поля не сбрасывает колонку. Успешный ответ возвращает актуальное значение этой беседы. Ошибка оставляет строку и требует, чтобы UI вернул чекбокс.

## Вне scope

MCP `spawn_subagent` на `:8091` не получает этот флаг и не меняет контракт.
