# Contract: web_search

**Title**: Веб-поиск агента  
**Description**: In-process tool `web_search` для координатора (пресет `default`) и роли субагента `web`. Тот же контракт для чата и MCP.

## Доступ

| Контекст | `web_search` |
|----------|--------------|
| Пресет `default` | да |
| Роль `web` | всегда да |
| Роль `general` | нет (только через `spawn_subagent(role="web")`) |
| Пресеты `image_gen` / `img2img` / `document_analysis` | нет |

## Параметры вызова

| Поле | Тип | Обязательность | Описание |
|------|-----|----------------|----------|
| `query` | string | да | Поисковая фраза |

## Провайдер

| Условие | `provider` | Поведение |
|---------|------------|-----------|
| `WEB_SEARCH_URL` пуст | `ddgs` | Встроенный поиск без API-ключа |
| `WEB_SEARCH_URL` задан | `url` | `GET {WEB_SEARCH_URL}` с query-параметром `q` |

## Успех (`status: ok`)

См. [web-search-result.json](./web-search-result.json).

```json
{
  "status": "ok",
  "query": "current weather berlin",
  "provider": "ddgs",
  "results": [
    {
      "title": "Example",
      "url": "https://example.com/page",
      "snippet": "Short excerpt…"
    }
  ]
}
```

- `results` может быть пустым массивом (ноль совпадений) — это не ошибка.
- Длина `results` ≤ `WEB_SEARCH_MAX_RESULTS` (default 5).

## Отказ (`status: rejected`)

| `error` | Когда |
|---------|--------|
| `empty_query` | Пустой/пробельный query |
| `timeout` | Таймаут HTTP или tool |
| `provider_error` | Ошибка ddgs / HTTP / разбора |
| `rate_limited` | Явный rate limit провайдера (если детектируется) |
| `invalid_web_search_url` | Override URL не http(s) |

Пример:

```json
{
  "status": "rejected",
  "error": "empty_query",
  "query": ""
}
```

**Запрещено**: возвращать `ok` с выдуманными `results`. Код `web_search_unconfigured` больше не штатный.

## URL-override: нормализация

1. Если тело — JSON с массивом результатов (или известной обёрткой) → map в `{title,url,snippet}`.
2. Иначе → один элемент: `title` (если есть), `url` = итоговый URL запроса, `snippet` = извлечённый текст (с клипом).

## Связанные настройки

| Env | Default | Смысл |
|-----|---------|--------|
| `WEB_SEARCH_URL` | пусто | Override; пусто = ddgs |
| `WEB_SEARCH_MAX_RESULTS` | `5` | Потолок hits |

## Инварианты

- Чат вызывает handler in-process; MCP — тот же handler; без self-call `:8091`.
- SSRF-политика относится к `fetch_url`, не расширяется на произвольные URL из выдачи поиска автоматически (модель сама вызывает `fetch_url` по выбранным ссылкам — с фильтром).
