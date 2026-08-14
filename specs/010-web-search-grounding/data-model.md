# Data Model: 010-web-search-grounding

## Search Hit (расширение 009)

| Поле | Тип | Правила |
|------|-----|---------|
| `id` | int | 1…N подряд после дедупа; обязателен при `status=ok` |
| `title` | string | как в 009 |
| `url` | string | уникален в массиве results (дедуп) |
| `snippet` | string | длина ≤ ~400 символов |

Не отдельная таблица БД.

## Web Search Result (tool payload)

Успех: `status`, `query`, `provider`, `results[]` (с `id`), `results_text` (human-readable блок `[n]`).

Отказ: без изменений 009 (`rejected` + error codes).

## Web Source (персист)

Элемент `content_json.web_sources[]` сообщения ассистента:

| Поле | Тип | Обязательность | Смысл |
|------|-----|----------------|--------|
| `url` | string | да | канонический URL из tool-result |
| `title` | string | нет | заголовок hit / страницы |
| `id` | int | нет | номер cite из search (если из hit) |
| `source` | string | да | `web_search` \| `fetch_url` |

Правила:
- Только из реальных tool-results хода (включая fold субагента).
- Дедуп по `url` при сборке turn.
- MUST NOT наполняться парсингом текста модели.
- Пустой список → ключ можно опустить или `[]`; UI блок не показывать.

Связь: Message (`content_json`) 1—N Web Source (embedded JSON).

## Fold Web Ingest

Из `web_search` ok payload:
- `quotes[]` ← snippets (clip, max quotes как в folding)
- `artifacts[]` ← `{kind: "url", url}`
- parent turn sources ← те же URL/title/id

Из `fetch_url` — как сейчас + участие в `web_sources`.

## TurnContext

Добавить `web_sources: list[dict] | None` рядом с `rag_sources`; propagировать в persister при финализации assistant message.

## Anti-loop state

`ConversationToolState._counts_by_name` для имён в `WEB_TOOL_NAMES`; порог `settings.max_same_tool_per_turn` (default 3).

## UI progress (не БД)

Стадии: `web_search` → label «Поиск в интернете…»; `fetch_url` → label загрузки страницы; `tool_done` summary для search: `{query} · {N} результатов`.
