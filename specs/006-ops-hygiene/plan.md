# Implementation Plan: Операционная гигиена генерации

**Branch**: `006-ops-hygiene` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/006-ops-hygiene/spec.md`

## Summary

Три точечных исправления после приёмки 005: (1) не сносить и заново создавать `data/generated/thumbs/` при retention; (2) при WS `busy` не терять текст реплики и не сбрасывать UI текущего хода; клиент блокирует повторную отправку **до** health/прогрева (`_sendInFlight`); (3) прогрев с loopback без сессии и алиас `POST /api/sd-warmup` на тот же handler, что UI.

## Technical Context

**Language/Version**: Python 3.11+, vanilla JS (существующий UI)

**Primary Dependencies**: FastAPI, Starlette SessionAuthMiddleware, pytest, httpx ASGI client

**Storage**: без новой схемы БД; каталог `data/generated/thumbs/` на диске

**Testing**: pytest, изолированный SQLite / tmp_path; без живого `:7860`; JS — ручная приёмка + контракт WS `code=busy`

**Target Platform**: web-chat `:8090` на этом хосте

**Project Type**: монолит FastAPI + Jinja/vanilla JS

**Performance Goals**: генерация и прогрев без дополнительной задержки; mkdir каталога превью — no-op если есть

**Constraints**: не рестартить LLM/SD; не ослаблять auth для LAN/медиа; не очередь реплик; не AUDIT-сплит оркестратора; не читать `.env` целиком

**Scale/Scope**: один оператор, три независимых среза (диск, WS/UI, auth прогрева)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Статья | Вердикт | Как соблюдаем |
|--------|---------|----------------|
| I Spec as source | PASS | Поведение из `spec.md`; код после plan/tasks |
| II As-is snapshots | PASS | 006 — новая фича поверх закрытых 000–005 |
| III LAN operator | PASS | UX busy важнее «молчаливого» reject; loopback-прогрев только для ops, LAN без сессии остаётся 401 |
| IV Layers | PASS | Очистка в `services/`; mkdir в `integrations/media_utils`; auth в `middleware/`; warmup alias в `api/`; UI в `static/js/` |
| V No base64 in LLM | PASS | Не трогаем контекст LLM |
| VI Tests | PASS | pytest на prune/mkdir, session loopback warmup, существующий WS busy; UI-контракт busy в onWsError |
| VII Language | PASS | specs/ RU; код EN (`busy`, `sd-warmup`) |
| VIII Ops | PASS | Не рестартим LLM/SD; после кода — только `./restart.sh` |
| IX One feature | PASS | Активная `specs/006-ops-hygiene` |

**Post-design re-check**: PASS. Алиас прогрева и исключение loopback — узкий контур, не микросервис. Очередь сообщений сознательно не вводим (Assumptions). Клиентская блокировка до health — UX LAN-оператора (III), без смены API.

## Project Structure

### Documentation (this feature)

```text
specs/006-ops-hygiene/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── ops-hygiene.md
└── tasks.md
```

### Source Code (repository root)

```text
app/services/cleanup_service.py          # не rmdir thumbs/
app/integrations/media_utils.py          # mkdir thumbs при записи
app/middleware/session_auth.py           # loopback + warmup paths
app/security/trusted_internal.py         # опционально хелпер is_loopback; не расширять trusted paths
app/api/router.py / app/api/config_api.py  # алиас POST /api/sd-warmup
static/js/chat.js                        # onWsError code=busy
static/js/chat/send-controller.js        # _sendInFlight до await; restore при busy
static/js/chat-composer.js               # isBusy: in-flight + серверный ход
static/js/chat-preload-models.js         # lock UI до health; статус прогрева при автоотправке
static/js/chat-messages.js               # pending-send; regenerate с той же блокировкой
tests/test_cleanup_service.py
tests/test_generated_media.py
tests/test_trusted_internal.py / новый test_sd_warmup_auth.py
tests/test_ws_system_events.py           # busy payload без регресса
specs/005-forge-neo-webui/quickstart.md  # путь прогрева
docs/HANDBOOK.md                         # одна строка, если путь указан
```

**Structure Decision**: тот же монолит `/root/web-chat`; три независимых зоны файлов (можно параллелить US1 и US3; US2 — JS + WS).

## Complexity Tracking

Нет нарушений конституции.
