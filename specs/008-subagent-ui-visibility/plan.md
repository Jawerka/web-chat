# Implementation Plan: Видимость субагентов в ленте

**Branch**: `008-subagent-ui-visibility` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/008-subagent-ui-visibility/spec.md`

## Summary

Поверх закрытой 007 оператор видит **явный live-индикатор** в пузыре текущего ответа и **постоянную метку** на сохранённом сообщении ассистента (роль, статус, title/summary). Канон факта — `subagent_runs`; снимок `content_json.subagents` — кэш UI, при GET истории сверка и обогащение из учёта (ложный «успех» без строки БД не показывается). Live-кадры WS 007 не меняются. Отдельно: `margin-top`/`padding-top` у user- и waiting-пузырей на токенах `--space-2`/`--space-3`, без смены `gap` ленты. Компактность 007 FR-014 сохраняется.

## Technical Context

**Language/Version**: Python 3.11+, vanilla JS (существующий UI)

**Primary Dependencies**: FastAPI, SQLAlchemy async, pytest; UI — `chat-messages.js` / `chat.js` / `chat-messages.css`

**Storage**: существующие PostgreSQL `subagent_runs` + `messages.content_json` (ключи `active_subagents`, `subagents`). Новой таблицы и Alembic-ревизии нет

**Testing**: pytest, временный SQLite, заголовки бесед `[pytest]`; persist + API enrich + лёгкий контракт payload; без живого LLM/SD

**Target Platform**: web-chat `:8090` на этом хосте (LAN / WireGuard)

**Project Type**: монолит FastAPI + Jinja/vanilla JS

**Performance Goals**: один пакетный `list_by_conversation` на выдачу истории (не N+1); метка — компактный список в пузыре, не полный след

**Constraints**: конституция III–VIII; не рестартить LLM/SD; не AUDIT-сплит `orchestrator.py`; не править `specs/007-llm-subagents/` (кроме ссылок); не читать `.env` целиком

**Scale/Scope**: один оператор, лента одной беседы; live + история + CSS-зазор

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Статья | Вердикт | Как соблюдаем |
|--------|---------|----------------|
| I Spec as source | PASS | Поведение из `spec.md`; код после plan/tasks |
| II As-is snapshots | PASS | 008 — новая фича поверх закрытой 007, не снимок 000–004 |
| III LAN operator | PASS | Без микросервисов, SPA, брокера; метка в той же ленте |
| IV Layers | PASS | LLM loop остаётся в services; enrich в repository/DTO при listing; `api/messages.py` тонкий; `integrations/` не импортирует `api/` |
| V No base64 in LLM | PASS | Снимок — JSON метаданных run; в LLM по-прежнему URL `/media/asset/…`; картинки в `content_json.images` + WS `image` |
| VI Tests | PASS | pytest persist/enrich/контракт; HANDBOOK §14.4; `[pytest]`; без live LLM/SD |
| VII Language | PASS | specs/ RU; поля `subagents`, `id` (= `subagent_runs.id`), enum статусов EN |
| VIII Ops | PASS | Схемы БД не трогаем; после кода только `./restart.sh`; LLM/SD не трогаем |
| IX One feature | PASS | Активная `specs/008-subagent-ui-visibility` (`.specify/feature.json`) |

**Post-design re-check**: PASS. Нет новой таблицы. WS 007 не ломаем. Сверка на GET не является LLM-циклом. CSS точечный, не gap всей ленты. Оркестратор не дробим.

## Project Structure

### Documentation (this feature)

```text
specs/008-subagent-ui-visibility/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── history-subagents.md
│   ├── history-subagent-badge.json
│   └── live-badge.md
└── checklists/requirements.md
```

`tasks.md` создаёт `/speckit-tasks`, не этот ход. Baseline 007 только как ссылка: `specs/007-llm-subagents/`.

### Source Code (repository root)

```text
app/db/repositories.py              # list_by_conversation; сверка/обогащение к assistant DTO
app/api/messages.py                 # GET history: после media enrich вызвать subagent enrich
app/api/schemas.py                  # MessageOut без нового top-level поля (content_json)
app/services/streaming_draft.py     # persist: done → subagents; finalize; active_subagents live
app/services/agent/subagent/status.py  # public item + поля summary для снимка
app/services/generation_state.py    # по-прежнему active_subagents для F5; не раздувать orchestrator
app/services/agent/orchestrator.py  # НЕ сплитовать; максимум тонкий вызов persist вне loop
static/js/chat-messages.js          # рендер метки при load истории + live список
static/js/chat.js                   # live WS → тот же .message-subagents
static/css/chat-messages.css        # заметный live; margin-top/padding-top user + waiting
tests/test_subagent_history.py      # API enrich, FR-009 (имя уточнит tasks)
tests/test_subagent_ui_persist.py   # снимок на done/finalize
tests/test_subagent_ws.py           # регрессия 007 F5
```

**Structure Decision**: Монолит как есть. Наблюдаемость — draft JSON + listing enrich + CSS/JS ленты. Новый пакет или сервис «фермы» не заводим. Оркестратор не дробим «ради AUDIT».

## Complexity Tracking

> Нет нарушений конституции, таблица пустая.

## Runtime pipeline (история и live)

```text
Ход (007, без изменения spawn):
  SubagentRunner → WS subagent_* → AssistantStreamDraft
       active_subagents (live)
       на done: subagents[] += терминальный элемент
  finalize черновика → messages.content_json.subagents, active_subagents=[]

GET /messages:
  MessageRepository.list_for_conversation
  MediaService.enrich_message_content_json
  сверка SubagentRunRepository (канон) → content_json.subagents в MessageOut

UI:
  load() → бейдж из content_json.subagents
  WS live → .message-subagents заметнее; после done статус не «идёт»
```

Исполнение **кода** на стенде — через Cursor-координатора: **1 воркер**; второй только на задачи `[P]` с **разными файлами** (как 007).
