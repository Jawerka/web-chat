# Implementation Plan: Субагенты LLM с координатором

**Branch**: `007-llm-subagents` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/007-llm-subagents/spec.md`

## Summary

Координатор текущей беседы делегирует тяжёлые задачи in-process субагентам (`spawn_subagent`) с изолированным контекстом. В историю модели родителя возвращается только свёртка (≤4096 символов + артефакты). Доступна вложенность координатор → субагент → специалист (глубина 2). Роли: image / document / web / general. Артефакты (картинки) остаются в той же беседе. Без микросервисов, без вызова собственного MCP.

## Technical Context

**Language/Version**: Python 3.11+, vanilla JS (существующий UI)

**Primary Dependencies**: FastAPI, SQLAlchemy async, Alembic, pytest, httpx (fetch_url)

**Storage**: PostgreSQL `subagent_runs` (Alembic) + тот же путь в SQLite `migrate.py`; лента `messages` без внутренних реплик worker

**Testing**: pytest, временный SQLite, заголовки бесед `[pytest]`, моки LLM/HTTP; без живого SD/веба в CI-наборе

**Target Platform**: web-chat `:8090` на этом хосте

**Project Type**: монолит FastAPI + Jinja/vanilla JS

**Performance Goals**: свёртка вместо полного следа; ≤2 живых субагента на ход; SD по-прежнему 1 одновременная генерация на процесс

**Constraints**: конституция III–V, VIII; не рестартить LLM/SD; не AUDIT-сплит `orchestrator.py`; не читать `.env` целиком; SSRF-запрет внутренних URL

**Scale/Scope**: один оператор, одна беседа, дерево глубины 2

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Статья | Вердикт | Как соблюдаем |
|--------|---------|----------------|
| I Spec as source | PASS | Поведение из `spec.md`; код после plan/tasks |
| II As-is snapshots | PASS | 007 — новая фича поверх закрытых 000–006 |
| III LAN operator | PASS | In-process, без брокера/SPA/микросервисов; UX статуса важнее «тихого» фона |
| IV Layers | PASS | WS по-прежнему зовёт `AgentOrchestrator`; цикл worker в `services/agent/subagent/`; tools в `integrations/`; `integrations/` не импортирует `api/` |
| V No base64 in LLM | PASS | Worker и координатор получают только HTTP URL `/media/asset/…`; картинки в `content_json` + WS `image` |
| VI Tests | PASS | Новые pytest на runner/fold/depth/SSRF/WS; изоляция HANDBOOK §14.4 |
| VII Language | PASS | specs/ RU; код EN (`spawn_subagent`, `subagent_runs`) |
| VIII Ops | PASS | Alembic + sqlite migrate; после кода `./restart.sh`; LLM/SD не трогаем |
| IX One feature | PASS | Активная `specs/007-llm-subagents` |

**Post-design re-check**: PASS. Рекурсивный runner — не второй сервис. MCP регистрирует те же tools, чат их по сети не вызывает. `fetch_url` с SSRF-фильтром не «enterprise hardening», а защита соседних хостов стенда (V/III). Промпты через Sys-prompt → seed.

## Project Structure

### Documentation (this feature)

```text
specs/007-llm-subagents/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── spawn-subagent.json
│   ├── ws-subagent.md
│   └── subagent-tools.md
└── tasks.md
```

### Source Code (repository root)

```text
app/services/agent/subagent/
├── __init__.py
├── runner.py          # изолированный ход worker
├── folding.py         # свёртка + потолок символов
├── roles.py           # RoleProfile + tool names
├── prompts.py         # system prompts ролей
├── limits.py          # depth/slots/timeout helpers
└── ssrf.py            # разрешён ли fetch_url
app/services/agent/orchestrator.py   # depth/slot в TurnContext; без большого рефакторинга
app/services/turn_context.py         # новые поля дерева
app/services/generation_state.py     # subagents[] для F5
app/integrations/tool_definitions.py # spawn_subagent + fetch_url + search + web_search
app/integrations/tool_executor.py    # прокидка ctx/depth в spawn
app/integrations/tools/handlers.py   # handle_spawn_subagent, fetch_url, search
app/integrations/mcp_server.py       # регистрация новых tools
app/db/models.py                     # SubagentRun
app/db/migrate.py                    # SQLite CREATE TABLE
alembic/versions/b0c1d2e3f4a5_subagent_runs.py
app/config.py / .env.example         # MAX_SUBAGENT_* , WEB_SEARCH_URL, MAX_FETCH_URL_BYTES
app/db/seed.py / docs/Sys-prompt.md  # указания координатору
app/api/websocket.py / ws_events.py  # кадры subagent_*
static/js/chat-ws.js                 # dispatch
static/js/chat.js / chat-messages.js # компактный статус
tests/test_subagent_*.py
tests/test_fetch_url_ssrf.py
tests/test_preset_tools.py           # spawn в наборах пресетов
```

**Structure Decision**: Монолит как есть. Новый пакет только под субагентов в `app/services/agent/subagent/`. Оркестратор не дробим «ради AUDIT».

## Complexity Tracking

> Нет нарушений конституции, таблица пустая.

## Runtime pipeline (координатор продукта)

```text
Оператор → WS user_message
  → AgentOrchestrator (depth=0, роль координатора)
       → LLM (tools пресета + spawn_subagent)
       → spawn_subagent(role, task, …)
            → SubagentRunner (depth=1, пустая история)
                 → tools роли; опционально spawn_subagent
                      → SubagentRunner (depth=2)
                           → spawn запрещён
                 → fold(result) → tool message родителю
       → финальный текст координатора + WS image как сейчас
```

Исполнение **кода** этой фичи на стенде — через Cursor-координатора с лимитом 1–2 воркера (см. tasks.md, секция Implementation strategy).
