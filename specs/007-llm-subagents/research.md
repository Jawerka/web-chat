# Research: 007-llm-subagents

## 1. Где живёт субагент

**Decision**: In-process `SubagentRunner` внутри того же uvicorn. Инструмент `spawn_subagent` в `ToolExecutor` вызывает раннер рекурсивно. Чат и MCP **не** ходят на `:8091` за субагентами.

**Rationale**: Конституция IV и III: инструменты in-process, без микросервисов и брокеров. Тот же `cancel_event`, семафор SD и `conversation_id` — артефакты сразу в текущей беседе.

**Alternatives considered**:
- Отдельный процесс/очередь Redis — запрещено III.
- Субагент как отдельная беседа в БД — засоряет список чатов, ломает F5/owner.
- Вызов собственного MCP по HTTP — запрещено IV.

## 2. Изоляция контекста

**Decision**: Субагент стартует с **пустого** списка сообщений: system prompt роли + одно user-поручение (цель, ограничения, UUID вложений, URL картинок/страниц). Полная история родителя **не** копируется. Опционально `brief` до `MAX_SUBAGENT_BRIEF_CHARS` (2000), если координатор явно передал.

**Rationale**: FR-002. Иначе фича не экономит контекст.

**Alternatives considered**:
- Копировать последние N реплик — снова раздувает worker и дублирует PII.
- Shared `llm_messages` по ссылке — утечка промежуточных tool-результатов обратно родителю.

## 3. Свёртка итога

**Decision**: Результат tool `spawn_subagent` — JSON (английские ключи) не длиннее `MAX_SUBAGENT_RESULT_CHARS` (4096) плюс список `artifact_urls` / `asset_ids`. Полный внутренний след пишется в `subagent_runs.trace_json` (для журнала/отладки) и **не** попадает в `history_to_llm_messages` родителя.

**Rationale**: FR-003, FR-011, SC-001/002.

**Alternatives considered**:
- Возвращать полный assistant text worker'а — снова забивает координатора.
- Только одна строка статуса — координатор не сможет ответить по документу.

## 4. Рекурсия и глубина

**Decision**: `TurnContext.subagent_depth`: 0 = координатор беседы, 1 = субагент, 2 = специалист. `spawn_subagent` при `depth >= MAX_SUBAGENT_DEPTH` (2) возвращает ошибку, не вызывает LLM. Дерево хранит `parent_run_id`.

**Rationale**: FR-005, SC-003. Два уровня закрывают «рабочий → узкий специалист» без фермы.

**Alternatives considered**:
- Неограниченная рекурсия — риск каскада на одной LLM.
- Только один уровень — не выполняет запрос про суб-суб агентов.

## 5. Параллелизм

**Decision**: На ход — `asyncio.Semaphore(MAX_CONCURRENT_SUBAGENTS)` = 2 живых прямых потомка одного родителя. Специалисты делят тот же семафор дерева. SD по-прежнему `Semaphore(1)` процесса (`_SD_TOOL_SEMAPHORE`). Независимые `spawn_subagent` в одном раунде — через существующий parallel tool_calls (`gather`), семафор ограничивает.

**Rationale**: FR-006, FR-018, лимит хоста 1–2 тяжёлых LLM-цикла. SC-007.

**Alternatives considered**:
- Неограниченный gather — две txt2img + два LLM хода положат стенд.
- Строго последовательно — хуже для независимых поручений.

## 6. Сообщения беседы vs запуски

**Decision**: Новая таблица `subagent_runs`. Worker **не** создаёт `messages` роли user/assistant в ленте. В ленту идут только: user оператора, assistant координатора, tool-сообщения координатора со **свёрткой**, картинки через существующий ingest (`content_json.images` + WS `image`).

**Rationale**: FR-014. Иначе чат превращается в лог агентов.

**Alternatives considered**:
- Скрытые messages с флагом `hidden_from_ui` — путаница в `MAX_HISTORY_MESSAGES` и RAG.
- Отдельная беседа на каждый run — см. §1.

## 7. Роли и набор tools

**Decision**:

| role | tools | когда |
|------|--------|--------|
| `image` | матрица ниже (не слепое пересечение с tools координатора) | генерация и перерисовка |
| `document` | `extract_text`, `search_conversation_documents` | PDF/поиск по беседе |
| `web` | `fetch_url`; `web_search` только если задан `WEB_SEARCH_URL` | чтение страниц |
| `general` | `extract_text`, `fetch_url`, `spawn_subagent` (если depth < max) | составные поручения |

Матрица image-worker по вкладке родителя:

| preset slug | Tools image-worker |
|-------------|--------------------|
| `default` | полный `IMAGE_TOOLS`: `generate_image`, `img2img`, `upscale_images`, `get_gallery` |
| `document_analysis` | то же |
| `image_gen` | `generate_image`, `upscale_images`, `get_gallery` (без `img2img`) |
| `img2img` | `img2img`, `upscale_images`, `get_gallery` (без `generate_image`) |

Координатор на Default/DOC **не** получает `generate_image` / `img2img` — только делегирует через `spawn_subagent`. Взаимное исключение txt2img↔img2img сохраняется только на соответствующих вкладках.

Координатор (depth=0) сохраняет tools пресета **и** получает `spawn_subagent`. Системный промпт требует делегировать многошаговое/большое. Страховка: tool-результат координатору длиннее `MAX_COORDINATOR_TOOL_RESULT_CHARS` (8000) усекается с пометкой (полный текст остаётся у вложения/run).

**Rationale**: На Default «нарисуй …» должно доходить до SD через image-worker, даже если у координатора нет SD-gen. Пересечение `IMAGE_TOOLS ∩ parent` оставляло worker без `generate_image`. Новый поисковый SaaS не обязателен (US6).

**Alternatives considered**:
- Забрать SD-tools у координатора сразу — ломает текущие пресеты, если spawn сбойнет.
- Одна роль `general` со всеми tools — worker снова тащит лишние схемы в контекст.
- Слепое пересечение с tools родителя — ломает Default/DOC (нет SD-gen у координатора → нет генерации у worker).

## 8. Сеть и SSRF

**Decision**: `fetch_url` — только `http`/`https`, лимит тела `MAX_FETCH_URL_BYTES` (1.5 MB), HTML → текст. Запрет: loopback, link-local, private/CGNAT, литералы хостов из `LLM_BASE_URL`, `SD_WEBUI_URL`, `PUBLIC_BASE_URL`, `TRUSTED_INTERNAL_IPS`. Без `WEB_SEARCH_URL` вызов `web_search` возвращает честный отказ (FR-013).

**Rationale**: LAN-стенд, не открывать внутренние API модели через субагента.

**Alternatives considered**:
- Любой URL «оператор же один» — риск задеть PostgreSQL/LLM с хоста чата.
- Встроенный краулер/поиск — вне scope, нет ключей в `.env.example`.

## 9. WS и F5

**Decision**: Новые кадры `subagent_start` / `subagent_progress` / `subagent_done` (английские ключи). `progress` дополняется `subagents[]` для компактной подписи. `get_generation_state` / WS `connected` добавляет `subagents` из незакрытых `subagent_runs` этого хода (по `source_user_message_id` + status in_progress). Картинки по-прежнему `type=image`.

**Rationale**: FR-015, SC-006, SC-008. Существующий `in_progress` уже есть; нужно только показать *кого* запустили.

**Alternatives considered**:
- Только логи сервера — оператор не видит статус (провал SC-006).
- Полный стрим текста worker'а в ленту — провал FR-014.

## 10. Промпты

**Decision**: Канон ролей — `docs/Sys-prompt.md` (секция субагентов), затем `app/db/seed.py` / `migrate.py` для текста координатора в пресетах. Промпты ролей worker — константы модуля `app/services/agent/subagent/prompts.py`, не отдельные пресеты бесед.

**Rationale**: Конституция: канон промптов в Sys-prompt, затем seed. Роли worker не должны плодить пресеты в UI.

**Alternatives considered**:
- Новый slug пресета «Координатор» — ломает привычные txt2img/img2img.
- Промпт только в коде без Sys-prompt — расхождение с каноном.

## 11. Отмена и лимиты

**Decision**: Тот же `cancel_event` хода. Таймаут run — `SUBAGENT_TIMEOUT_SEC` (по умолчанию `MCP_TIMEOUT`, не больше). Раунды worker — `MAX_SUBAGENT_TOOL_ROUNDS` (6, меньше родителя). Anti-loop SD общий на процесс/ход через существующий `ConversationToolState` **хода координатора** (не обнулять вложенностью) **или** отдельный счётчик на дерево с тем же потолком `MAX_SAME_TOOL_PER_TURN` на весь ход. Выбрано: счётчик anti-loop **на весь ход беседы** (дерево делит его).

**Rationale**: FR-007, FR-018.

**Alternatives considered**:
- Свой anti-loop на каждый worker — 3×n генераций обходят лимит.
