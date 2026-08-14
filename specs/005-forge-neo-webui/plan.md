# Implementation Plan: Поддержка WebUI Forge Neo

**Branch**: `005-forge-neo-webui` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/005-forge-neo-webui/spec.md`

## Summary

На том же `SD_WEBUI_URL` научить чат работать с Forge Neo **дополнительно** к классическому A1111/Forge: автоопределение профиля, эталонный рецепт anima/Qwen (ER SDE / Beta / CFG 4 / Shift 3 / 32 шага), поле Shift в txt2img/img2img, прогрев без классического reload, здоровье по выбранному чекпоинту. Классика сохраняет текущие умолчания стенда.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: FastAPI, httpx, requests, существующий SD WebUI `--api` (A1111/Forge и Forge Neo)

**Storage**: без новой схемы БД; пресеты `image_gen` / `img2img` обновляются из seed (SQLite `migrate.py`, Postgres — Alembic data-revision)

**Testing**: pytest, изолированный SQLite, без живого `:7860` в CI; ручная приёмка — `quickstart.md`

**Target Platform**: web-chat `:8090`; SD `192.168.88.52:7860` (смена программы на хосте, не смена URL)

**Project Type**: монолит FastAPI + внешний WebUI

**Performance Goals**: детект профиля ≤ 1 с при кэше; генерация — в пределах `REQUEST_TIMEOUT`; health JSON по-прежнему за секунды

**Constraints**: не рестартить LLM/SD; не трогать оркестратор сверх точечной подстановки рецепта в system/tools; base64 в LLM запрещён; AUDIT-сплит оркестратора вне scope

**Scale/Scope**: один оператор, один URL генерации, два взаимоисключающих WebUI

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Статья | Вердикт | Как соблюдаем |
|--------|---------|----------------|
| I Spec as source | PASS | Поведение из `spec.md`; код после plan/tasks |
| II As-is snapshots | PASS | 005 — новая фича поверх закрытого baseline 000–004, код менять можно |
| III LAN operator | PASS | Автодетект, без второго сервиса/URL/SPA |
| IV Layers | PASS | Профиль и payload в `integrations/`; health/warmup вызывают их из `services/` и `api/`; `integrations/` не импортирует `api/` |
| V No base64 in LLM | PASS | Init img2img по-прежнему с сервера; base64 только к WebUI |
| VI Tests | PASS | Новые unit-тесты профиля/рецепта/payload/warmup/health; существующие sd/agent тесты зелёные |
| VII Language | PASS | Артефакты `specs/` и docstring — RU; идентификаторы/JSON — EN (`shift`, `flavor`) |
| VIII Ops | PASS | Не рестартим SD/LLM; Alembic только data-update пресетов; после кода — `./restart.sh` |
| IX One feature | PASS | Активная `specs/005-forge-neo-webui` |

**Post-design re-check**: PASS. Контракты не вводят микросервис и не кладут base64 в LLM. Alembic — data-only. Точечные вызовы из оркестратора/history_builder не равны AUDIT-сплиту.

## Project Structure

### Documentation (this feature)

```text
specs/005-forge-neo-webui/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── sd-forge-neo.md
└── tasks.md              # /speckit-tasks — не этот ход
```

### Source Code (repository root)

```text
app/integrations/sd_backend.py      # NEW: детект neo/classic, кэш, sysinfo
app/integrations/sd_recipe.py       # NEW: эталон anima + resolve явных аргументов
app/integrations/sd_tools.py        # payload txt2img + shift
app/integrations/img2img_service.py # payload img2img + shift
app/integrations/sd_warmup.py       # skip reload-checkpoint на neo
app/integrations/tool_schemas.py    # optional shift; omit → recipe
app/integrations/tool_definitions.py
app/integrations/mcp_server.py      # те же args, если проброс generate_image
app/services/health_service.py      # выбранный checkpoint + метка neo
app/services/img2img_tool_coalesce.py  # ключ shift
app/services/agent/orchestrator.py  # точечно: suffix рецепта / tools defaults
app/services/agent/history_builder.py
app/services/llm_context.py
app/api/config_api.py               # warmup/sd-ready текст без ложного 502
app/config.py                       # SD_NEO_* , опционально SD_WEBUI_FLAVOR
.env.example
docs/Sys-prompt.md
app/db/seed.py
app/db/migrate.py                   # SQLite overwrite пресетов (уже есть)
alembic/versions/                   # Postgres: UPDATE presets image_gen/img2img
tests/test_sd_backend.py
tests/test_sd_recipe.py
tests/test_sd_warmup.py             # дополнить
tests/test_sd_tools.py              # payload shift
docs/HANDBOOK.md                    # после кода, тот же ход implement
```

**Structure Decision**: существующий монолит `app/`; новый код только в `integrations/` (+ тонкие вызовы из services/api). Отдельного пакета/сервиса нет.

## Complexity Tracking

Нет нарушений.
