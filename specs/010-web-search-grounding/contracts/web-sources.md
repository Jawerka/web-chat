# Контракт: web_sources и выдача поиска (010)

## `content_json.web_sources`

Массив объектов, сохранённых с сообщением ассистента. Источник истины — серверная сборка из tool-results, не текст модели.

Схема: [web-sources.json](./web-sources.json).

Пример:

```json
{
  "web_sources": [
    {
      "id": 1,
      "title": "Example page",
      "url": "https://example.com/a",
      "source": "web_search"
    },
    {
      "title": "Example page",
      "url": "https://example.com/a",
      "source": "fetch_url"
    }
  ]
}
```

Дедуп по URL на стороне сборки turn допустим (одна запись на URL предпочтительна).

## `web_search` result (обновление 009)

Схема: [web-search-result.json](./web-search-result.json).

Успех дополнительно:
- `results[].id` — integer ≥ 1
- `results_text` — string с блоками `[n] Title` / URL / Snippet

## UI

- Live progress: русские labels для `web_search` / `fetch_url`.
- Постоянный блок: «Источники из сети (N)» — список ссылок из `web_sources`.
- `tool_done.summary` для search: query и N.

## Fold

`web_search` results → quotes + artifacts `kind=url` (+ sources для родителя). См. data-model.md.
