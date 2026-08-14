# Research: 008-subagent-ui-visibility

Связь с закрытым baseline: [007-llm-subagents/research.md](../007-llm-subagents/research.md) (делегирование, `subagent_runs`, WS). Здесь только наблюдаемость в ленте и CSS-зазор. Решения владельца зафиксированы; маркеров `[NEEDS CLARIFICATION]` нет.

## 1. Форма снимка: `content_json.subagents` vs `active_subagents`

**Decision**: Два массива в `content_json` сообщения ассистента:

- `active_subagents` — только живые запуски (`queued` | `running`). Семантика 007 для F5 / WS `connected.subagents` **не меняется**.
- `subagents` — завершённые запуски хода (`succeeded` | `failed` | `cancelled` | `rejected`). Кэш UI для постоянной метки.

Запись только из runner/draft при реальном `id` (= `subagent_runs.id`; кадр `subagent_*` или строка учёта). Текст модели без run **не** пишет ни один массив. Ключ `run_id` в JSON элемента **не** вводить.

На `subagent_done`: элемент уходит из `active_subagents` и попадает (или обновляется) в `subagents` с итоговым `status` и кратким `summary`/`title`. На finalize черновика: `active_subagents = []`, `subagents` содержит все терминальные run хода (дозапись из учёта, если кэш неполный).

**Rationale**: Сейчас `AssistantStreamDraft.apply_subagent_event` **удаляет** run из `active_subagents` на `done` и не сохраняет факт. Единый список со `status` заставил бы `generation_state` фильтровать живых и рискнул бы F5 007. Отдельный `subagents` — минимальный дельта-кэш поверх уже существующего live-массива.

**Alternatives considered**:

- Единый `subagents[]` со `status` (live+история) — проще одна форма, но ломает контракт 007 `active_subagents` / `connected.subagents` и фильтр F5.
- Только `subagent_runs`, без снимка в сообщении — каждое открытие истории всегда ходит в учёт (это всё равно канон), но spec FR-006 требует снимок при сохранении хода как кэш UI.
- Писать метку в `content_text` — ложные слова модели неотличимы от факта; нарушает FR-005.

## 2. Enrich API: repository vs serializer

**Decision**: Обогащение при отдаче истории (`GET /api/conversations/{id}/messages`), не в LLM-цикле.

- Выборка: `SubagentRunRepository` — пакетно по `conversation_id` (новый узкий `list_by_conversation`, плюс уже есть `list_by_conversation_and_user_message`).
- Сверка и сборка массива метки: helper в слое `db/` или `services/` (рядом с DTO), вызываемый из listing-пути так же, как `MediaService.enrich_message_content_json`.
- Роутер `app/api/messages.py` остаётся тонким: список сообщений → media enrich → **subagent enrich** → `MessageOut`. Цикла LLM нет.
- `MessageOut` **не** получает новое top-level поле: метка живёт в `content_json.subagents` (и при живом ходе — `active_subagents`).
- GET **не обязан** писать сверку обратно в БД (в отличие от media import). Канон — `subagent_runs`; снимок — кэш, записанный на persist хода.

При конфликте приоритет у БД (FR-008, FR-009):

| Учёт (`subagent_runs`) | Снимок (`content_json`) | Выдача |
|---|---|---|
| нет запуска | есть «успех» / любой список | метки нет (массив пуст / ключ опущен) |
| есть запуск | пуст / нет ключа | обогатить из учёта, метка есть |
| `failed` / `cancelled` / `rejected` | `succeeded` | статус учёта, не успех |
| `succeeded` | другой статус или нет id | статус учёта |

Лишние id только в снимке отбрасываются. Несколько run одного хода — отдельные элементы, без слияния.

**Rationale**: Конституция IV — API не содержит LLM loop; enrich в repository/DTO допустим. Пакетный list избегает N+1. Не раздувать `orchestrator.py`.

**Alternatives considered**:

- Только serializer без repository — нет доступа к `subagent_runs`, сверка невозможна.
- Писать сверку в оркестратор в конце хода — раздувает orchestrator (запрет AUDIT-сплита / конституция).
- Новое поле `MessageOut.subagents` — дублирует снимок; клиент уже читает `content_json`.
- Write-back сверки в `messages.content_json` на каждый GET — лишние UPDATE; канон и так в учёте.

## 3. Привязка run → assistant message

**Decision**: Новая таблица и новая FK-колонка **не нужны**. Канон 007: `subagent_runs.source_user_message_id` = user-сообщение хода. Координатор (depth=0) не строка в таблице.

Как найти сообщение ассистента этого хода:

1. **Во время хода**: черновик `AssistantStreamDraft` — его `id` и есть assistant message; persist снимка пишется в этот `content_json`.
2. **В истории**: для user-сообщения `U` окно хода — сообщения после `U` до следующего user. Assistant хода = первое сообщение с `role=assistant` в этом окне (tool-сообщения координатора со свёрткой пропускаются). Nested specialist (`parent_run_id`, depth=2) имеет тот же `source_user_message_id` → тот же пузырь, тот же компактный список.

**Rationale**: Модель 007 уже привязывает run к ходу. Отдельная `assistant_message_id` дублировала бы draft id и усложнила бы Alembic без нужды.

**Alternatives considered**:

- Колонка `assistant_message_id` на `subagent_runs` — избыточно: draft создаётся после user, id известен только после `_ensure_message`; риск гонки queued→running.
- Привязка по равенству `messages.id == run.id` — разные сущности.
- Метка на user-пузыре — spec требует метку на сообщении **ассистента**.

## 4. Live CSS vs history badge

**Decision**: Один DOM-паттерн `.message-subagents` / `.message-subagent` внутри пузыря ассистента.

- **Live**: те же WS-кадры 007 (`subagent_start` / `progress` / `done`, `progress.subagents`, `connected.subagents`). Контракт 007 **не править**. Клиент делает индикатор заметнее: контраст не `--text-muted`, явный статус «идёт», `data-status` / класс по `status`. Пока ход открыт, после `done` элемент остаётся в списке с итоговым статусом (не исчезает как «идёт»).
- **История**: при `load()` ленты рендер из enriched `content_json.subagents`. Пустой массив / нет ключа → `hidden`, без пустой рамки (FR-016).
- Отдельных пузырей исполнителя нет (007 FR-014 / 008 FR-002).

Файлы: `static/js/chat-messages.js`, `static/js/chat.js`; стили — `static/css/chat-messages.css`. Тёмная тема (`body.dark-theme`) и `.has-live-preview` учитываются; ширина waiting и размер превью не трогаются правилами метки.

**Rationale**: Live и история — два состояния одной наблюдаемости (спека US1/US2), не второй журнал. WS уже несёт роль/title/status.

**Alternatives considered**:

- Новый WS-тип `subagent_badge` — дублирует 007.
- Отдельный экран «ферма агентов» — вне scope, конституция III.
- Рендер метки из `content_text` regex — ложные слова модели.

## 5. Не ломать 007 FR-014 (компактность)

**Decision**: 008 усиливает заметность **внутри** пузыря ответа координатора. Запрещено:

- пузыри user/assistant от worker;
- полный внутренний след (`trace_json`, промпты, HTML) в ленте и в снимке;
- раздувание `app/services/agent/orchestrator.py` ради этой фичи;
- вызов собственного MCP `:8091` из чата.

Снимок метки: `id`, `role`, `status`, `title`, опционально `summary`, `depth`, для live ещё `stage` / `detail`. Не копировать `task`, `brief`, `trace_json`.

**Rationale**: Assumptions spec и конституция IV/III. Компактность 007 — инвариант SC-006.

**Alternatives considered**:

- Показать свёртку tool-message как пузырь — засоряет ленту, провал FR-014.
- Скрытые `messages` worker — отклонено уже в 007 research §6.

## 6. CSS-отступ user / waiting

**Decision**: В `static/css/chat-messages.css` добавить `margin-top` и при необходимости `padding-top` на:

- `.chat-message.user`
- `.chat-message.assistant.streaming.waiting.is-busy`
- текущий селектор waiting без контента: `.chat-message.assistant.streaming.is-busy:not(.has-content):not(.has-images):not(.has-reasoning)`

Токены: `--space-2` (8px) и/или `--space-3` (12px) из `static/css/tokens.css`. **Не** менять `gap` у `.chat-messages` в `chat-layout.css` без необходимости.

Правила `.has-live-preview` (ширина `--assistant-bubble-width`, padding превью) **не** переопределять ради зазора: внешний `margin-top` на пузыре, без увеличения ширины `fit-content` waiting. Светлая и тёмная тема: те же селекторы, без новой темы.

**Rationale**: US4 / FR-013–015. Зазор у пузыря, а не у всей ленты — точечно лечит «липкость» user и waiting к предыдущему элементу и шапке.

**Alternatives considered**:

- Увеличить `.chat-messages { gap }` — затрагивает все типы строк, владелец запретил без нужды.
- Отступ на `.message-row` — задел бы actions и не только пузырь.
- Менять padding `.has-live-preview` — риск регресса размера превью (FR-015).

## 7. Тесты и эксплуатация

**Decision**: pytest на persist снимка и API-enrich (три случая FR-009); лёгкий контрактный тест payload метки (ключи/enum). Без живого LLM/SD. Изоляция HANDBOOK §14.4, заголовки бесед `[pytest]`. CSS: приёмка visual в quickstart + проверка, что waiting остаётся `width: fit-content`, а `.has-live-preview` сохраняет ширину пузыря. После кода — только `./restart.sh` (не LLM/SD).

**Rationale**: Конституция VI, VIII; spec FR-017.

**Alternatives considered**:

- Playwright против живого хода — хрупко на стенде, тянет LLM/SD.
- Не покрывать сверку — провал SC-004.
