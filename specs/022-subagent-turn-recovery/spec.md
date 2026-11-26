# Feature Specification: Восстановление запусков субагентов после рестарта

**Feature Branch**: `022-subagent-turn-recovery`

**Created**: 2026-10-22

**Status**: Released

**Input**: Продолжить roadmap T031–T033: привязать запуски к ходу и экземпляру процесса, завершать осиротевшие queued/running после рестарта и не показывать старые ветки в live generation status.

## User Scenarios & Testing

### User Story 1 — Однозначно определить владельца запуска (Priority: P1)

После перезапуска оператор может понять, к какому сообщению-ходу и экземпляру web-chat относилась каждая запись субагента. Идентификатором хода служит уже сохраняемый `source_user_message_id`; идентификатор экземпляра процесса фиксируется отдельно.

**Why this priority**: Без владельца нельзя безопасно отличить живой запуск от записи старого процесса.

**Independent Test**: Создать запуск через repository и проверить идентичность user-message turn и process instance в модели и обеих поддерживаемых схемах БД.

**Acceptance Scenarios**:

1. **Given** новый SubagentRun, **When** он сохраняется, **Then** у него есть source user message как turn identity и process_instance_id текущего процесса.
2. **Given** историческая запись до миграции, **When** миграция добавляет новое поле, **Then** существующая terminal история не меняется, а process_instance_id остаётся null до recovery.

### User Story 2 — Безопасно завершить незаконченные запуски старого процесса (Priority: P1)

После старта приложения запуски, оставшиеся queued/running от предыдущего экземпляра, становятся терминальными orphan records. Система не повторяет неизвестный LLM/SD вызов, сохраняет уже записанные частичные материалы и может многократно выполнить recovery.

**Why this priority**: Старый `running` не должен выглядеть живой работой или запускать повторную генерацию после рестарта.

**Independent Test**: На временной PostgreSQL/SQLite базе создать queued, running и terminal rows; выполнить recovery дважды и сравнить статусы, результаты и ошибки.

**Acceptance Scenarios**:

1. **Given** queued/running от другого или неизвестного process instance, **When** startup recovery выполняется, **Then** запись становится failed с `process_restarted`, временем завершения и partial result.
2. **Given** terminal run либо run текущего экземпляра, **When** recovery выполняется повторно, **Then** запись не изменяется.
3. **Given** orphan содержит result_json с citations, quotes или artifacts, **When** он переводится в terminal, **Then** эти данные сохраняются и отмечаются как частичные.

### User Story 3 — Показывать только живые ветки текущего хода (Priority: P1)

При reconnect/F5 оператор видит live-status субагентов только для user-message turn, который действительно выполняется сейчас в этом процессе. Старые статусы остаются на историческом ответе и не появляются в новом ходе.

**Why this priority**: Устаревший badge сообщает, что завершённая работа всё ещё выполняется.

**Independent Test**: Для одной беседы создать два user turns и старую live запись, начать второй turn и проверить generation-status/connected.

**Acceptance Scenarios**:

1. **Given** connected во время активного turn, **When** выбираются live SubagentRun rows, **Then** совпадают process_instance_id и source_user_message_id активного turn.
2. **Given** следующий turn той же беседы, **When** первый turn уже завершён, **Then** старые live rows и draft cache не попадают в `subagents` нового generation-status.
3. **Given** terminal rows предыдущего хода, **When** загружается история, **Then** они остаются видимыми у исторической assistant-реплики.

## Edge Cases

- Старые строки без process_instance_id считаются orphan, если имеют queued/running статус.
- Повторный startup recovery не меняет уже terminal result, timestamp или error.
- Recovery выполняется после схемных миграций, но до запуска очереди и приёма запросов.
- Ошибка миграции должна остановить startup до recovery; ошибка recovery не должна молча открыть UI со stale live rows.
- Незаконченная SD-операция никогда не возобновляется автоматически.
- Временный disconnect не меняет владение активным turn; завершение background task очищает активный turn id.

## Requirements

### Functional Requirements

- **FR-001**: Система MUST трактовать `source_user_message_id` как стабильный идентификатор пользовательского turn для SubagentRun.
- **FR-002**: Каждый новый SubagentRun MUST сохранять UUID `process_instance_id` текущего экземпляра приложения.
- **FR-003**: PostgreSQL MUST получить отдельную Alembic migration; SQLite MUST получить идемпотентную migrate-функцию. Миграции MUST сохранять исторические строки и поля.
- **FR-004**: До старта очереди приложение MUST переводить queued/running строки не текущего process instance, включая строки с null process id, в failed с error `process_restarted` и finished_at.
- **FR-005**: Recovery MUST быть идемпотентным и MUST сохранять существующие result_json/trace_json, помечая известное содержимое как partial с warning о рестарте.
- **FR-006**: Recovery MUST NOT повторять LLM, SD или другой tool side effect.
- **FR-007**: Live snapshots в generation-status/connected MUST фильтроваться по текущему process instance и source_user_message_id активного turn.
- **FR-008**: Исторические terminal snapshots MUST оставаться привязанными к своему user-message turn; stale live draft cache MUST NOT оживлять их.
- **FR-009**: Повторные вызовы, reconnect и startup recovery MUST сохранять корректность при пустой истории, отсутствующем draft и уже финализированном запуске.

## Key Entities

- **Turn identity**: существующий UUID `source_user_message_id`, который обозначает user-message ход без дублирования колонки.
- **Process instance**: случайный UUID на жизнь одного app process; сохраняется у каждого нового SubagentRun.
- **SubagentRun**: текущая таблица учёта; исторические terminal rows остаются неизменными.
- **Active turn state**: in-memory пара conversation_id/user_message_id, действующая пока background task хода жива.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Новые записи во всех тестируемых путях имеют однозначный source message и process instance.
- **SC-002**: Два recovery подряд дают одинаковый результат; terminal rows остаются побайтно эквивалентными по статусу/result/error/timestamps.
- **SC-003**: Ни одна запись старого процесса не остаётся queued/running после успешного startup recovery.
- **SC-004**: Во время live snapshot 100% возвращённых записей относятся к активному user turn и current process.
- **SC-005**: Частичные quotes, citations и artifacts переживают recovery; SD/LLM вызов после restart не повторяется.

## Assumptions

- Один активный Uvicorn app process обслуживает базу на этом сервере; внутренние queue workers остаются частью одного process instance.
- `source_user_message_id` уже уникально идентифицирует ход, поэтому отдельный `turn_id` не добавляется.
- Старые null process IDs не могут принадлежать новому процессу и должны завершаться как orphan.
- Статус orphan — `failed`, чтобы не изображать успех операции, исход которой неизвестен.
- Alembic используется для PostgreSQL; SQLite startup migration остаётся идемпотентной и без SQL ручного запуска.
