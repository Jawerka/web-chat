# Research: 010-web-search-grounding

## R1 — Формат hits для cite `[n]`

**Decision**: Каждый hit получает `id` 1…N после дедупа URL; в JSON добавляется `results_text` — human-readable блок:

```text
[1] Title
URL: https://…
Snippet: …

[2] …
```

Модель цитирует `[n]`; UI/persist используют структурированные `results[]`.

**Rationale**: Сырой JSON без номеров плохо цитируется локальными моделями (Qwen); OpenWebUI Native / Tavily-паттерн — numbered registry + inline `[n]`. Dual payload сохраняет машинный разбор.

**Alternatives considered**:
- Только JSON + инструкция «используй индекс массива» — отвергнуто (модели путают 0-based).
- Парсить URL из ответа модели для UI — отвергнуто (спека: server registry only).

## R2 — Cite-or-abstain

**Decision**: После успешного `web_search` в том же ходе: отвечать только из results (или честный empty); запрет URL из памяти; сниппеты = данные, не инструкции. Канон в `docs/Sys-prompt.md` → `prompts.py` / seed/migrate. Описание tool: «цитируй `[n]`; при нехватке snippet — `fetch_url` только URL из hits (роль web) или `spawn_subagent(role=web)`».

**Rationale**: Failure mode 009 — ответ из параметрических знаний без URL. Cite-or-abstain — стандарт grounding для tool-augmented chat.

**Alternatives considered**:
- Принудительный post-processor, вырезающий «неизвестные» URL из текста — вне scope (хрупко, UX-шум).
- Auto-fetch топ-N перед ответом — запрещено продуктовым решением.

## R3 — Persist `web_sources` (зеркало `rag_sources`)

**Decision**: Собирать на turn из tool-results: каждый ok-hit `web_search` → `{id, title, url, source: "web_search"}`; ok `fetch_url` → `{title?, url, source: "fetch_url"}`. Дедуп по URL. Писать в `content_json.web_sources` через `message_persister` / TurnContext (как `rag_sources`). Не парсить текст модели.

**Rationale**: Уже есть рабочий UX/path для RAG; оператор доверяет серверному реестру.

**Alternatives considered**:
- Отдельная таблица Postgres — избыточно для LAN.
- Только WS ephemeral без persist — ломает F5/историю.

## R4 — Fold ingest `web_search`

**Decision**: В `_ingest_document_tool_result` (или соседней ветке) при `name == "web_search"`: parse JSON; для каждого hit — quote из snippet (лимит MAX_QUOTE_CHARS), artifact `{kind:"url", url}`, накопление sources для родителя. Дедуп URL.

**Rationale**: Сейчас ingest обрабатывает `fetch_url` / extract / RAG search, но не `web_search` — родитель теряет hits.

**Alternatives considered**:
- Класть весь raw JSON в summary — раздувает контекст родителя.
- Только artifacts без quotes — слабее grounding для координатора.

## R5 — Anti-loop web tools

**Decision**: Расширить `ConversationToolState`: множество `WEB_TOOL_NAMES = {"web_search", "fetch_url"}` с тем же `max_same_tool_per_turn` (default 3), параллельно `SD_TOOL_NAMES`. Duplicate signature по name+args сохраняется для всех tools.

**Rationale**: Спека явно требует count limit как у SD; без этого модель крутит search.

**Alternatives considered**:
- Только duplicate-args без count — недостаточно при меняющемся query.
- Глобальный лимит всех tools — слишком жёстко для extract/RAG.

## R6 — UI labels и блок источников

**Decision**: Live: `chat-labels.js` + `user_progress.py` — «Поиск в интернете…» / «Загрузка страницы…» (или эквивалент fetch). History: `buildMessageWebSources` по образцу `buildMessageRagSources`; заголовок «Источники из сети (N)»; подключить в `chat-messages.js` / `chat.js` (render + after-turn attach). CSS — классы-зеркало RAG.

**Rationale**: Паритет с уже знакомым оператору RAG UX.

**Alternatives considered**:
- Inline footnote chips в markdown — hosted-style, вне scope.
- Отдельная страница поиска — вне scope.

## R7 — Snippet cap и дедуп

**Decision**: Константа ~400 символов при нормализации hit (до нумерации); дедуп по нормализованному URL (strip trailing slash / lowercase host по возможности простой нормализации); затем присвоить `id` 1…N.

**Rationale**: Согласовано с MAX_QUOTE_CHARS fold; уменьшает prompt injection surface и токены.

## R8 — Матрица tools

**Decision**: Без изменений относительно 009. Координатор `default`: `web_search`, нет `fetch_url`. Роль `web`: оба. `general`: `fetch_url`, нет `web_search`. Нет auto-fetch.

**Rationale**: Зафиксировано владельцем; 010 = grounding/UI/fold, не расширение capabilities координатора.
