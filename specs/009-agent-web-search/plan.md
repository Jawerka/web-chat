# Implementation Plan: Встроенный веб-поиск для агента

**Branch**: `009-agent-web-search` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/009-agent-web-search/spec.md`

## Summary

Включить `web_search` без обязательного `WEB_SEARCH_URL`: по умолчанию in-process провайдер **ddgs** (без API-ключа); если URL задан — прежний `GET …?q=`. Tool у пресета координатора `default` и всегда у роли `web`. Единый JSON `{status, query, provider, results[{title,url,snippet}]}`. Честный reject без выдуманных hits. Переопределяет 007 FR-013.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: FastAPI, httpx (URL override), **ddgs** (default search), pytest

**Storage**: N/A — новых таблиц нет; результаты поиска не персистятся

**Testing**: pytest с mock ddgs / httpx; временный SQLite; без живого интернета в CI-наборе

**Target Platform**: web-chat `:8090` (этот хост), исходящий интернет для ddgs

**Project Type**: монолит FastAPI + Jinja/vanilla JS

**Performance Goals**: типичный поиск ≤ timeout tool (`extract_timeout_sec` / существующий tool timeout); ≤ `WEB_SEARCH_MAX_RESULTS` (default 5) hits

**Constraints**: конституция III–IV, VIII–IX; in-process ToolExecutor; без MCP self-call; без микросервиса; SSRF `fetch_url` без изменений; не рестартить LLM/SD

**Scale/Scope**: один оператор; один tool path для чата и MCP

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Статья | Вердикт | Как соблюдаем |
|--------|---------|----------------|
| I Spec as source | PASS | Поведение из `spec.md`; код после plan/tasks |
| II As-is snapshots | PASS | 009 — новая фича поверх закрытых 000–008 |
| III LAN operator | PASS | Нет микросервиса/SPA/брокера; ddgs in-process; UX поиска важнее «тишины» без SearXNG |
| IV Layers | PASS | Handler → `web_search_query` в `services/agent/subagent/`; `integrations/` не импортирует `api/`; чат не self-call MCP |
| V No base64 in LLM | PASS | Поиск возвращает URL/текст, не картинки base64 |
| VI Tests | PASS | Обновить/добавить pytest; mock провайдеров; изоляция HANDBOOK §14.4 |
| VII Language | PASS | specs/ RU; код EN; JSON keys EN |
| VIII Ops | PASS | Только `./restart.sh` web-chat; зависимости в `requirements.txt`; `.env.example` без секретов |
| IX One feature | PASS | Активная `specs/009-agent-web-search`; 008 закрыта |

**Post-design re-check**: PASS. ddgs — библиотека в том же процессе, не сервис. Override URL — опциональный операторский вход. MCP регистрирует тот же handler.

## Project Structure

### Documentation (this feature)

```text
specs/009-agent-web-search/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── web-search.md
│   └── web-search-result.json
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
requirements.txt                          # + ddgs
app/config.py                             # web_search_max_results
.env.example                              # WEB_SEARCH_URL / WEB_SEARCH_MAX_RESULTS
app/services/agent/subagent/web_fetch.py  # web_search_query: ddgs | URL
app/services/agent/subagent/roles.py      # web_role_tools всегда + web_search
app/services/agent/subagent/prompts.py    # coordinator + web prompts
app/integrations/tool_definitions.py      # description; PRESET default + web_search
app/integrations/tools/handlers.py        # errors provider_error/rate_limited
app/integrations/mcp_server.py            # docstring
docs/Sys-prompt.md                        # эталон промптов при изменении
docs/HANDBOOK.md                          # §9.6
AGENTS.md                                 # при необходимости
tests/test_fetch_url_ssrf.py              # обновить unconfigured → ddgs path
tests/test_web_search.py                  # новые: mock ddgs, URL override, matrix
tests/test_preset_tools.py                # default содержит web_search
```

**Structure Decision**: существующий монолит; логика поиска остаётся рядом с `fetch_url` в `web_fetch.py` (или тонкий `web_search.py` с реэкспортом — предпочтение: расширить `web_fetch.py`, чтобы не плодить модули без нужды).

## Complexity Tracking

> Нет нарушений конституции, требующих justification.
