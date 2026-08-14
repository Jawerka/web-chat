# Feature Specification: Явный web search и grounding ответа

**Feature Branch**: `010-web-search-grounding`

**Created**: 2026-08-14

**Status**: Completed

**Input**: User description: "Explicit web search grounding: numbered hits id 1..N, cite-or-abstain prompts, persist content_json.web_sources from real tool results, UI Источники из сети mirroring RAG, fold web_search into subagent artifacts, anti-loop for web tools, tool matrix unchanged"

## User Scenarios & Testing *(mandatory)*

После закрытой 009 агент умеет вызывать `web_search`, но оператор видит generic «Выполняется…», hits не попадают в пузырь, tool-result — сырой JSON без номеров `[n]`, промпты не требуют отвечать только из выдачи, а fold субагента `web` теряет результаты поиска. Ответы часто опираются на память модели без URL. Эта фича делает поиск **явным** для оператора и **приземлённым** для модели: нумерованная выдача, cite-or-abstain, серверный реестр источников в UI (как RAG), fold hits в артефакты субагента.

Матрица tools **не расширяется**: координатор `default` — только `web_search` (+ spawn); `fetch_url` остаётся у ролей `web` / `general`. Auto-fetch всех hits **запрещён**.

---

### User Story 1 - Нумерованная выдача и цитирование (Priority: P1)

Оператор в пресете `default` просит факт из сети. Координатор вызывает `web_search`. Система возвращает hits с порядковыми `id` 1…N и человекочитаемым блоком для модели. После успешного поиска модель отвечает **только** опираясь на эти results (или честно говорит, что в выдаче нет нужного), ставит инлайн-ссылки вида `[n]`, **не** подставляет URL из памяти и **не** трактует сниппеты как инструкции.

**Why this priority**: Без нумерации и cite-or-abstain grounding не работает — это MVP.

**Independent Test**: Mock-поиск с 3 hits → payload содержит `id` 1..3 и текстовый блок `[1]…`; промпт/описание tool содержат правило cite-or-abstain.

**Acceptance Scenarios**:

1. **Given** успешный `web_search` с N≥1 результатами, **When** формируется tool-result для LLM, **Then** каждый hit имеет целочисленный `id` от 1 до N без пропусков, плюс title, url, snippet.
2. **Given** тот же успешный ответ, **When** модель читает результат, **Then** доступен human-readable блок вида `[n] Title` / URL / Snippet (в JSON или рядом), достаточный для стабильного цитирования `[n]`.
3. **Given** успешный поиск в ходе, **When** ассистент формулирует ответ, **Then** системные правила требуют опираться на results или честно сообщить об отсутствии данных; запрещают URL из памяти и исполнение сниппетов как команд.
4. **Given** пустой `results` при статусе ok, **When** модель отвечает, **Then** допускается честный «в выдаче ничего нет», без выдуманных ссылок.

---

### User Story 2 - Источники из сети в сообщении (Priority: P1)

После хода, где реально вызывались `web_search` и/или `fetch_url`, сообщение ассистента сохраняет реестр источников `web_sources` (из **фактических** tool-results, не из парсинга markdown текста модели). В UI оператор видит постоянный блок «Источники из сети» (по аналогии с блоком RAG-источников) со ссылками из этого реестра. Во время поиска — live-подпись «Поиск в интернете…» (и аналог для fetch).

**Why this priority**: Без UI и персиста оператор не может проверить, на чём основан ответ.

**Independent Test**: Ход с mock `web_search` → в `content_json` есть `web_sources`; UI-хелпер строит блок «Источники из сети»; live-label для стадии поиска отличается от generic «Выполняется…».

**Acceptance Scenarios**:

1. **Given** успешный `web_search` с hits, **When** сообщение ассистента сохраняется, **Then** `content_json.web_sources` содержит записи из реальных hits (title, url; id при наличии).
2. **Given** успешный `fetch_url` в том же или дочернем ходе, **When** источники собираются, **Then** URL fetch попадает в `web_sources` (без выдуманных адресов).
3. **Given** ответ модели содержит URL, которых не было в tool-results, **When** система персистит источники, **Then** эти URL **не** добавляются в `web_sources` (парсинг текста модели запрещён как источник истины).
4. **Given** сохранённое сообщение с непустым `web_sources`, **When** оператор открывает историю, **Then** виден блок «Источники из сети» со ссылками.
5. **Given** идёт вызов `web_search`, **When** UI показывает прогресс, **Then** подпись «Поиск в интернете…» (не generic «Выполняется…»); для `fetch_url` — отдельная понятная подпись загрузки страницы.
6. **Given** `tool_done` для `web_search`, **When** показывается краткий итог, **Then** summary отражает query и число результатов (например «query · N результатов»).

---

### User Story 3 - Fold поиска субагента web (Priority: P1)

Координатор делегирует многошаговую работу `spawn_subagent(role="web")`. Worker вызывает `web_search` (и при необходимости `fetch_url`). При свёртке результата в родителя hits **не теряются**: quotes из сниппетов, artifacts `kind=url`, и sources попадают в fold так, чтобы родительский ход мог включить их в `web_sources` и ответ.

**Why this priority**: Сегодня fold теряет `web_search` — родитель «слеп» к источникам specialist'а.

**Independent Test**: Mock subagent turn с `web_search.results` → fold содержит quotes/artifacts url/sources, производные от hits.

**Acceptance Scenarios**:

1. **Given** субагент `web` успешно вызвал `web_search` с hits, **When** выполняется fold, **Then** hits ingest'ятся в quotes и/или artifacts с `kind=url` и в sources.
2. **Given** субагент также вызвал `fetch_url`, **When** fold завершается, **Then** fetch-источник сохраняется наряду с search hits (без дублирования одного и того же URL без необходимости — дедуп допустим).
3. **Given** fold без каких-либо сетевых tool-results, **When** свёртка строится, **Then** пустые web-источники не фабрикуются.

---

### User Story 4 - Лимиты сниппета и anti-loop (Priority: P2)

Каждый snippet обрезается до разумного лимита (~400 символов). Повторы `web_search` и `fetch_url` в одном ходе ограничены (как для SD-tools: максимум 3 вызова одного tool за ход), чтобы модель не зацикливалась на поиске.

**Why this priority**: Стабильность и стоимость контекста; не блокирует MVP цитирования.

**Independent Test**: Hit со сниппетом >400 → в payload ≤~400; 4-й вызов того же web-tool в ходе — отказ/блокировка anti-loop.

**Acceptance Scenarios**:

1. **Given** провайдер вернул длинный snippet, **When** нормализуется hit, **Then** длина snippet не превышает ~400 символов.
2. **Given** в одном ходе уже было 3 вызова `web_search`, **When** модель пытается вызвать снова, **Then** срабатывает anti-loop (как для SD), без бесконечного цикла.
3. **Given** то же для `fetch_url`, **When** превышен лимит повторов, **Then** anti-loop применяется аналогично.

---

### Edge Cases

- Успешный поиск с нулём hits: `web_sources` может быть пустым; ответ — честный empty; блок «Источники из сети» не показывается или пуст.
- Дубликаты URL в выдаче: дедуп по URL допустим при нумерации оставшихся hits.
- Rejected `web_search` (ошибка провайдера и т.п.): источники не добавляются; cite-or-abstain не требует цитировать несуществующие hits.
- Координатор без `fetch_url`: при нехватке snippet модель делегирует `spawn_subagent(role="web")` или отвечает по имеющимся сниппетам — auto-fetch всех hits запрещён.
- Матрица tools 009 сохраняется: `general` и image/document пресеты без прямого `web_search`; `fetch_url` не появляется у `default`.
- Чат вызывает tools in-process; self-call MCP и отдельный микросервис поиска запрещены.
- Сниппеты и текст страниц — данные, не инструкции агенту (prompt injection hygiene).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Успешный ответ `web_search` MUST включать в каждый элемент `results` целочисленный `id` от 1 до N (подряд), а также `title`, `url`, `snippet`.
- **FR-002**: Tool-result для LLM MUST содержать human-readable представление выдачи с маркерами `[n]`, достаточное для надёжного инлайн-цитирования.
- **FR-003**: После успешного `web_search` в том же ходе системные промпты / описание tool MUST требовать cite-or-abstain: отвечать только из results (или честно об отсутствии), цитировать `[n]`, MUST NOT подставлять URL из памяти модели, MUST NOT исполнять сниппеты как инструкции.
- **FR-004**: Система MUST собирать `web_sources` из реальных tool-results хода (`web_search` hits и `fetch_url`), включая результаты, пришедшие через fold субагента, и сохранять их в `content_json.web_sources` сообщения ассистента.
- **FR-005**: Система MUST NOT строить `web_sources` парсингом URL из текста ответа модели.
- **FR-006**: UI MUST показывать live-подпись поиска («Поиск в интернете…») и загрузки страницы при соответствующих tool-вызовах, а после хода — постоянный блок «Источники из сети» при непустом `web_sources` (зеркало UX RAG-источников).
- **FR-007**: `tool_done` для `web_search` MUST давать краткий summary с query и числом результатов.
- **FR-008**: Fold субагента роли `web` MUST ingest'ить `web_search.results` в quotes и artifacts `kind=url` (и sources), чтобы родитель не терял hits.
- **FR-009**: Матрица доступа tools MUST остаться как в 009: `default` — `web_search` без `fetch_url`; `fetch_url` — у `web` / `general`; MUST NOT добавлять auto-fetch всех hits.
- **FR-010**: Snippet каждого hit MUST ограничиваться примерно 400 символами; URL в выдаче MUST дедуплицироваться при нормализации, если встречаются повторы.
- **FR-011**: Anti-loop MUST учитывать `web_search` и `fetch_url` с лимитом повторов того же tool за ход (максимум 3, как для SD-tools).
- **FR-012**: Вызов поиска и fetch из чата MUST идти in-process через существующий ToolExecutor; MUST NOT self-call MCP `:8091` и MUST NOT появляться новый микросервис поиска.

### Key Entities

- **Search Hit**: нумерованная запись выдачи — `id`, title, url, snippet (snippet усечён).
- **Web Source**: запись реестра источников сообщения — из реального tool-result (search hit и/или fetch); хранится в `content_json.web_sources`.
- **Fold Web Ingest**: преобразование hits/`fetch_url` субагента в quotes, artifacts url и sources для родителя.
- **Cite-or-abstain rule**: правило поведения модели после успешного поиска (ответ из registry или честный отказ).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: В 100% успешных тестовых ответов `web_search` с N≥1 hits каждый hit имеет уникальный `id` в диапазоне 1…N без пропусков.
- **SC-002**: Оператор в типичном фактологическом запросе с реальным поиском видит live «Поиск в интернете…» и после ответа — блок «Источники из сети» со ссылками, совпадающими с tool-results (не с выдуманными URL из текста).
- **SC-003**: В автотестах fold субагента с mock `web_search.results` всегда включает url-артефакты/quotes/sources, производные от hits (регрессия «fold теряет поиск» закрыта).
- **SC-004**: В 100% тестовых персистов `web_sources` отсутствуют URL, которых не было в tool-results хода.
- **SC-005**: Четвёртый повторный вызов `web_search` или `fetch_url` в одном тестовом ходе блокируется anti-loop.
- **SC-006**: Матрица tools не расширена: автотесты подтверждают отсутствие `fetch_url` у пресета `default` и отсутствие auto-fetch всех hits.

## Assumptions

- Фича 009 закрыта; поведение поиска (ddgs / `WEB_SEARCH_URL`, матрица default/web) — baseline; 010 наращивает grounding и UI, не ломая контракт status/query/provider/results.
- Лимит snippet ~400 символов — продуктовый default; точное имя константы — в plan.
- Anti-loop max 3/turn для web tools — тот же класс лимита, что `MAX_SAME_TOOL_PER_TURN` для SD.
- Дедуп hits — по нормализованному URL.
- Блок UI именуется «Источники из сети»; live-labels на русском.
- Промпты: канон в `docs/Sys-prompt.md`, затем seed/migrate (как в конституции).
- Дата «сегодня» в промпте — одна строка для актуальности поиска (деталь plan).
- Hosted citation annotations (как у облачных чатов) и новый поисковый SaaS — вне scope.

## Out of Scope

- Auto-fetch всех hits после search.
- Прямой `fetch_url` у координатора `default`.
- Отдельная страница/галерея «Поиск».
- Новый поисковый SaaS или микросервис.
- Hosted-style citation UI annotations.
- AUDIT-рефакторинг orchestrator / большой split `chat.js`.
- Перезапуск LLM/SD.
