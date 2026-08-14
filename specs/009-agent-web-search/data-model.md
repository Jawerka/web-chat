# Data Model: 009-agent-web-search

## Обзор

Новых таблиц БД **нет**. Сущности — только runtime JSON tool-result.

## Search Hit (логическая)

| Поле | Тип | Обязательность | Описание |
|------|-----|----------------|----------|
| `title` | string | да (может быть `""`) | Заголовок результата |
| `url` | string | да | HTTP(S) URL от провайдера |
| `snippet` | string | да (может быть `""`) | Краткий текст |

**Валидация**:
- Не персистится.
- Число hits ≤ `web_search_max_results` (default 5).
- URL не выдумывается handler'ом.

## Web Search Result (логическая)

| Поле | Тип | Описание |
|------|-----|----------|
| `status` | `"ok"` \| `"rejected"` | Исход |
| `query` | string | Нормализованный (strip) запрос |
| `provider` | `"ddgs"` \| `"url"` | Только при `ok` (рекомендуется; при reject можно опустить) |
| `results` | Search Hit[] | При `ok`; при reject обычно отсутствует или `[]` |
| `error` | string | При `rejected`: `empty_query`, `timeout`, `provider_error`, `rate_limited`, `invalid_web_search_url` |
| `detail` | string | Опционально, усечённое пояснение |

### Переходы

```text
call web_search(query)
  → empty query     → rejected / empty_query
  → WEB_SEARCH_URL set
       → HTTP ok + normalize → ok / provider=url
       → HTTP fail / timeout → rejected
  → WEB_SEARCH_URL empty
       → ddgs ok (± empty results) → ok / provider=ddgs
       → ddgs error / rate limit / timeout → rejected
```

Устаревший код `web_search_unconfigured` **не** является целевым состоянием 009.

## Конфиг (не БД)

| Setting | Env | Default | Смысл |
|---------|-----|---------|--------|
| `web_search_url` | `WEB_SEARCH_URL` | `""` | Пусто → ddgs; иначе URL override |
| `web_search_max_results` | `WEB_SEARCH_MAX_RESULTS` | `5` | Потолок hits |

## Связи с существующими сущностями

- `ToolResult.content` — JSON-строка контракта выше.
- `subagent_runs` / `messages` — без новых полей; поиск не кэшируется.
- MCP tool `web_search` — тот же payload.
