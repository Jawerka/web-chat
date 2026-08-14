# Contract: инструменты субагентов и пресетов

Имена функций — английские, совпадают у чата и MCP.

## Новые tools

| Имя | Кто вызывает | Назначение |
|-----|----------------|------------|
| `spawn_subagent` | координатор (все пресеты); `general` при depth&lt;2 | запуск изолированного исполнителя |
| `search_conversation_documents` | роль `document` | поиск по чанкам документов этой беседы (RAG) |
| `fetch_url` | роль `web`, `general` | текст публичной HTTP(S) страницы |
| `web_search` | роль `web` только если `WEB_SEARCH_URL` задан | поиск по фразе; иначе отказ |

## Параметры `search_conversation_documents`

- `query` (string, required)
- `top_k` (integer, default из `RAG_SEARCH_TOP_K`, max 10)

Результат: список `{attachment_id, quote, score}` суммарно ≤ лимита свёртки. Чужие беседы — отказ.

## Параметры `fetch_url`

- `url` (string, required)

Отказ: не http(s), SSRF-зона, слишком большой ответ, таймаут. Успех: `{url, title, text}` с усечением.

## Параметры `web_search`

- `query` (string, required)

Если поисковый вход не задан: `{status:"rejected", error:"web_search_unconfigured"}`.

## Пресеты координатора (дополнение)

К существующему набору 002 **добавляется** `spawn_subagent`:

| slug | tools |
|------|--------|
| `default` | `extract_text`, `get_gallery`, `spawn_subagent` |
| `image_gen` | `generate_image`, `upscale_images`, `get_gallery`, `spawn_subagent` |
| `img2img` | `img2img`, `upscale_images`, `spawn_subagent` |
| `document_analysis` | `extract_text`, `spawn_subagent` |

### Матрица tools роли `image` (worker)

Интерпретация «все инструменты» на Default/DOC: полный набор SD у **image-worker**, не у координатора. Роли `document` / `web` / `general` без изменений.

| Вкладка (preset slug) | Tools image-worker |
|-----------------------|--------------------|
| Default (`default`) | `generate_image`, `img2img`, `upscale_images`, `get_gallery` |
| DOC (`document_analysis`) | то же (полный `IMAGE_TOOLS`) |
| txt2img (`image_gen`) | `generate_image`, `upscale_images`, `get_gallery` — **без** `img2img` |
| img2img (`img2img`) | `img2img`, `upscale_images`, `get_gallery` — **без** `generate_image` |

Правило взаимного исключения txt2img↔img2img — только на вкладках `image_gen` / `img2img`. На Default/DOC worker получает оба режима генерации.

## MCP

Те же четыре имени регистрируются на in-process MCP. Реализация — тот же `ToolExecutor`/`SubagentRunner`, не HTTP на себя.

## Лимиты (конфиг)

| Переменная | Default | Смысл |
|------------|---------|--------|
| `MAX_SUBAGENT_DEPTH` | 2 | ниже координатора |
| `MAX_CONCURRENT_SUBAGENTS` | 2 | живых в дереве хода |
| `MAX_SUBAGENT_TOOL_ROUNDS` | 6 | раунды LLM↔tools у worker |
| `MAX_SUBAGENT_RESULT_CHARS` | 4096 | размер свёртки |
| `MAX_SUBAGENT_BRIEF_CHARS` | 2000 | brief |
| `MAX_COORDINATOR_TOOL_RESULT_CHARS` | 8000 | страховка усечения tool-результата родителю |
| `SUBAGENT_TIMEOUT_SEC` | 0 (= `MCP_TIMEOUT`) | таймаут одного run |
| `MAX_FETCH_URL_BYTES` | 1572864 | тело `fetch_url` |
| `WEB_SEARCH_URL` | пусто | опциональный поисковый вход |
