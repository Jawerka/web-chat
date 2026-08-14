---
description: "Исполнимый список задач: операционная гигиена генерации"
---

# Tasks: Операционная гигиена генерации

**Input**: Design documents from `/specs/006-ops-hygiene/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/ops-hygiene.md](./contracts/ops-hygiene.md), [quickstart.md](./quickstart.md)

**Tests**: обязательны (конституция VI, FR-011). pytest без `:7860`. TDD red-green не требуется: тест сразу после кода той же истории.

**Organization**: фазы по user stories. На этом хосте координатор implement — **1–2** воркера.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: можно параллельно (другой файл, нет зависимости от незакрытой задачи)
- **[Story]**: US1…US3 только в фазах user story
- В описании — точный путь файла

## Path Conventions

Монолит `/root/web-chat`: `app/`, `static/js/`, `tests/`.

Запреты: не рестартить LLM/SD; не читать `.env` целиком; не очередь реплик; не класть warmup в `_TRUSTED_PATH_*`; не сплитить orchestrator; `integrations/` не импортирует `api/`.

---

## Phase 1: Setup

**Purpose**: без новых пакетов и миграций.

- [X] T001 Подтвердить зоны из `plan.md` (cleanup / media_utils / session_auth / config_api / chat JS). Новых зависимостей pip и Alembic-ревизий нет.

**Checkpoint**: можно параллелить US1 и US3.

---

## Phase 2: Foundational

Нет общего blocking foundation (три независимых среза). Пропуск.

---

## Phase 3: User Story 1 - Миниатюра на диск (Priority: P1) 🎯 MVP

**Goal**: пустой `thumbs/` не сносится prune; `make_thumbnail` создаёт каталог; нет ERROR «No such file».

**Independent Test**: pytest cleanup + make_thumbnail без заранее созданного thumbs/.

**FR**: FR-001, FR-002, FR-003.

- [X] T002 [US1] В `app/services/cleanup_service.py` `_prune_empty_dirs`: не удалять `media_utils.GENERATED_THUMB_ROOT` (сравнение resolve-путей). Корни `GENERATED_ROOT` / `UPLOAD_ROOT` не rmdir (как сейчас — только потомки).
- [X] T003 [US1] В `app/integrations/media_utils.py` `make_thumbnail`: перед записью `GENERATED_THUMB_ROOT.mkdir(parents=True, exist_ok=True)`.
- [X] T004 [US1] В `tests/test_cleanup_service.py`: после `run_filesystem_cleanup` на пустом generated каталог `thumbs/` существует. В `tests/test_generated_media.py`: `make_thumbnail` успешен, если thumbs/ заранее не создавали.

**Checkpoint**: US1 закрыт автотестами.

---

## Phase 4: User Story 2 - Busy не теряет реплику (Priority: P1)

**Goal**: WS `code=busy` — предупреждение, текст в поле, нет ложного пузыря, текущий ход не сбрасывается.

**Independent Test**: существующий `tests/test_ws_system_events.py` (второй tab → busy) зелёный; ручной сценарий quickstart § Acceptance.

**FR**: FR-004…FR-007.

- [X] T005 [US2] В `static/js/chat/send-controller.js` и `static/js/chat-messages.js`: помечать оптимистичный user-bubble (нет `messageId`) атрибутом `data-pending-send="1"`; хранить текст/вложения последней попытки на `app` до ack/`done`.
- [X] T006 [US2] В `static/js/chat.js` `onWsError`: если `code === 'busy'` — `showError`, вернуть текст в composer (и вложения, если были), удалить `[data-pending-send]`, **не** вызывать `endStreaming()`, не сбрасывать `_generationResumeActive` / in_progress. Прочие коды — как сейчас.
- [X] T007 [US2] В `static/js/chat-composer.js` `isBusy`: учитывать серверный ход (`app.streaming` **или** `_generationResumeActive` **или** `currentConv.in_progress`). Кнопка отправки остаётся скрытой, пока сервер занят.
- [X] T008 [P] [US2] Регресс: `tests/test_ws_system_events.py` и `tests/test_ws_busy_acquire.py` остаются зелёными (payload `code=busy` не менять, кроме допустимого уточнения `message`).

**Checkpoint**: второй send при busy не убивает UI первого хода.

---

## Phase 5: User Story 3 - Прогрев с loopback (Priority: P2)

**Goal**: алиас `/api/sd-warmup`; loopback без cookie не 401; LAN без сессии — 401.

**Independent Test**: pytest ASGI: loopback warmup 200/502, не 401; чужой IP без cookie — 401.

**FR**: FR-008…FR-010.

- [X] T009 [US3] Хелпер loopback IP в `app/security/access.py` (или рядом с `client_ip_from_request`): `127.0.0.1` / `::1` / IPv6-mapped. Не расширять `_TRUSTED_PATH_*` в `app/security/trusted_internal.py`.
- [X] T010 [US3] В `app/middleware/session_auth.py`: пути `POST /api/sd-warmup` и `POST /api/config/sd-warmup` без сессии разрешены **только** если клиент loopback. Остальной `/api/*` без изменений.
- [X] T011 [US3] Алиас в `app/api/router.py` (или `config_api.py` без prefix): `POST /api/sd-warmup` вызывает тот же `warmup_sd`, что `/api/config/sd-warmup`. Тело/ответ не менять.
- [X] T012 [US3] Тесты в `tests/test_sd_warmup_auth.py` (новый): auth_enabled, loopback POST обоих путей — не 401; не-loopback без cookie — 401; `GET /api/conversations` с loopback без cookie по-прежнему 401. Мок SD, без `:7860`.

**Checkpoint**: curl с 127.0.0.1 на короткий путь не 401.

---

## Phase 6: Polish

- [X] T013 [P] Поправить путь в `specs/005-forge-neo-webui/quickstart.md` и при необходимости `specs/005-forge-neo-webui/contracts/sd-forge-neo.md`: оба URL прогрева валидны. Строка в `docs/HANDBOOK.md` / `README.md`, если путь указан.
- [X] T014 `ruff check app tests` и pytest: `tests/test_cleanup_service.py tests/test_generated_media.py tests/test_ws_system_events.py tests/test_ws_busy_acquire.py tests/test_trusted_internal.py tests/test_sd_warmup_auth.py`. Не ставить `WEB_CHAT_TEST_CLEANUP_LIVE`.
- [X] T015 `./restart.sh` (только web-chat). Прогнать `quickstart.md` § Прогрев loopback и § Диск превью. Чат-acceptance US2 — у оператора, если ход живой.
- [X] T016 В `specs/README.md` статус 006: после всех `[X]` и quickstart — `закрыта`; иначе оставить «implement в работе». Фичу 007 не начинать.

---

## Координатор (LXC, лимит 1–2 воркера)

`[X]` только после проверки файлов (и pytest, если задача про тест). Коммиты не делать.

### Дорожки

| Воркер | Зона | Файлы |
|--------|------|--------|
| A | диск превью | `app/services/cleanup_service.py`, `app/integrations/media_utils.py`, `tests/test_cleanup_service.py`, `tests/test_generated_media.py` |
| B | прогрев auth | `app/security/access.py`, `app/middleware/session_auth.py`, `app/api/router.py`, `app/api/config_api.py`, `tests/test_sd_warmup_auth.py` |

US2 (JS) — после US1 или параллельно, **не** тем же воркером, что правит `chat.js`, если уже занят. На этом хосте предпочтительно **один** воркер последовательно: T001 → US1 → US3 → US2 → Polish (US1 и US3 не пересекаются — можно 2 воркера).

### Порядок

1. T001.
2. US1 (T002–T004) и/или US3 (T009–T012) параллельно при 2 воркерах.
3. US2 (T005–T008) одним воркером.
4. T013–T016 одним воркером.

Не параллелить двух воркеров на один файл.

---

## Dependencies

- US1, US2, US3 независимы после T001.
- T016 после T015.

## Parallel example

```text
Worker A: T002–T004
Worker B: T009–T012
```

## Implementation Strategy

MVP = US1. Затем US3 (ops curl), затем US2 (UI). После T015 — ручной чат US2.

## Notes

- `AUTH_ENABLED=false` не ломать: middleware и так пропускает всех.
- 502 от мёртвого SD на loopback warmup допустим; 401 — нет.

---

## Phase 7: Convergence (2026-08-14)

Код опережал спеку: блокировка отправки до health/прогрева. Спека/plan/research/contracts/quickstart обновлены (FR-012, FR-013, SC-005). Задачи ниже уже в коде — `[X]` без повторного implement.

- [X] T017 [US2] В `static/js/chat/send-controller.js` и `static/js/chat-messages.js` (`runRegenerate`): синхронный `_sendInFlight` до любых `await`; повторный вызов — no-op; `finally` снимает флаг.
- [X] T018 [US2] В `static/js/chat-composer.js` `isBusy` включает `_sendInFlight`.
- [X] T019 [US2] В `static/js/chat-preload-models.js` `ensureBeforeSend`: `beginPreloadSession` до `GET /api/health`; при прогреве показывать `onProgress` оператору; не держать кнопку «Отправить» активной на время проверок.

