---
description: "Исполнимый список задач: поддержка WebUI Forge Neo"
---

# Tasks: Поддержка WebUI Forge Neo

**Input**: Design documents from `/specs/005-forge-neo-webui/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/sd-forge-neo.md](./contracts/sd-forge-neo.md), [quickstart.md](./quickstart.md)

**Tests**: обязательны (конституция VI, plan.md). pytest с mock httpx/requests; **не** ходить на `:7860`. TDD red-green не требуется: тест сразу после кода той же истории.

**Organization**: фазы по user stories. На этом хосте координатор implement — **1–2** воркера (см. секцию «Координатор»).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: можно параллельно (другой файл, нет зависимости от незакрытой задачи)
- **[Story]**: US1…US4 только в фазах user story
- В описании — точный путь файла

## Path Conventions

Монолит `/root/web-chat`: `app/`, `tests/`, `alembic/versions/`, `docs/`.

Контракт и эталон: `specs/005-forge-neo-webui/contracts/sd-forge-neo.md`. Негатив Neo:

`score 1, score 2, score 3, blurry, worst quality, low quality, bad anatomy, jpeg, jpeg artifacts, signature, watermark, censored, bar censor, logo`

Запреты на весь ход: не рестартить LLM/SD; не читать `.env` целиком; не сплитить `orchestrator.py` (AUDIT вне scope); `integrations/` не импортирует `api/`; в LLM нет base64.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: имена конфига Neo рядом с классическими `SD_*`, без смены умолчаний стенда.

- [X] T001 Добавить в `app/config.py` поля Settings (классические `sd_sampler`/`sd_steps`/`sd_cfg_scale`/`sd_schedule_type`/`sd_negative_prompt` **не** менять): `sd_webui_flavor: str = "auto"` (`auto`|`neo`|`classic`); `sd_neo_sampler: str = "ER SDE"`; `sd_neo_schedule_type: str = "Beta"`; `sd_neo_cfg_scale: float = 4.0`; `sd_neo_shift: float = 3.0`; `sd_neo_steps: int = 32`; `sd_neo_negative_prompt: str` = эталонный негатив из контракта. Env-имена: `SD_WEBUI_FLAVOR`, `SD_NEO_*` как в `contracts/sd-forge-neo.md`.
- [X] T002 [P] Дописать те же переменные с комментариями в `.env.example` (блок Stable Diffusion). Файл `.env` не трогать и не дампить.

**Checkpoint**: Settings читает новые ключи; классика в `.env.example` по-прежнему Euler a / Simple / 22 / CFG 5.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: профиль WebUI и резолвер рецепта. Без них payload/прогрев/health/промпты не начинать.

**⚠️ CRITICAL**: user stories ждут закрытия этой фазы.

### Детект (`SdBackendProfile`)

- [X] T003 Создать `app/integrations/sd_backend.py`: dataclass `SdBackendProfile` (`flavor: neo|classic`, `version: str`, `preset: anima|other`, `checkpoint: str`, `supports_reload_checkpoint: bool`) по `data-model.md`. Функции: sync `detect_sd_backend(base_url: str) -> SdBackendProfile` и async-обёртка `detect_sd_backend_async` (для health/warmup). Порядок как в контракте: (1) `SD_WEBUI_FLAVOR` ∈ {neo,classic} → взять его; (2) `GET {base}/internal/sysinfo` → `Version` ≈ `neo` (без регистра) → `neo`; (3) иначе `GET /sdapi/v1/sd-modules` успех **и** `POST /sdapi/v1/reload-checkpoint` даёт 404 → `neo`; (4) иначе `classic`. **Никогда** не вызывать `GET /sdapi/v1/cmd-flags`. Кэш `{normalized_url: (profile, expires_monotonic)}`, TTL 45 с. `invalidate_sd_backend_cache(base_url=None)` — при ошибке генерации/прогрева и при смене URL. `preset=anima`, если flavor=neo и (`forge_preset` из `GET /sdapi/v1/options` = `anima` **или** checkpoint содержит `anima`/`qwen` без регистра); иначе при neo `preset=other`. `supports_reload_checkpoint=False` на neo.
- [X] T004 Написать `tests/test_sd_backend.py` (mock httpx/requests, без `:7860`): sysinfo `Version=neo` → neo; fallback sd-modules 200 + reload 404 → neo; sysinfo classic/пусто → classic; override `SD_WEBUI_FLAVOR=classic` побеждает sysinfo neo; кэш TTL не бьёт сеть повторно в окне 45 с; `invalidate` сбрасывает кэш; cmd-flags в вызовах нет.

### Рецепт (`SdRecipe`)

- [X] T005 Создать `app/integrations/sd_recipe.py`: dataclass `SdRecipe` (steps, sampler_name, scheduler, cfg_scale, shift: float|None, width, height, negative_prompt, clip_skip: int|None). `recipe_for_profile(profile) -> SdRecipe`: classic → текущие `settings.sd_*`, `shift=None`, clip_skip не задавать; neo+anima → `SD_NEO_*` + shift 3.0 + clip_skip 2; neo+other → shift из `SD_NEO_SHIFT`, семплер/шаги/CFG/негатив **не** подменять на ER SDE (остаются классические `SD_*` кроме shift). `resolve_sd_recipe(profile, explicit: mapping) -> SdRecipe`: явное ненулевое/непустое поле побеждает; `None` и пустой `negative_prompt` = взять рецепт (не «без негатива»). Хелпер `live_sd_system_suffix(profile, recipe) -> str` вида `Live SD: neo anima · ER SDE / Beta / CFG 4 / Shift 3 / 32` (для classic — без Shift).
- [X] T006 Написать `tests/test_sd_recipe.py`: neo+anima полный эталон (32 / ER SDE / Beta / 4 / 3 / clip 2 / негатив контракта); neo+other есть shift, нет подмены семплера на ER SDE; classic `shift is None`; explicit sampler/steps/cfg/shift/negative побеждают; пустой negative → рецепт.

**Checkpoint**: Foundation ready — можно параллелить US1 (payload+промпты txt2img) и US4 (прогрев+health) разными воркерами.

---

## Phase 3: User Story 1 - Картинка из чата на Forge Neo (Priority: P1) 🎯 MVP

**Goal**: txt2img из чата на Neo с эталоном anima; явные аргументы побеждают; сведения содержат Sampler / Schedule / CFG / Shift.

**Independent Test**: mock txt2img: omit полей → payload как эталон Neo; classic → без `distilled_cfg_scale`. Ручная приёмка — `quickstart.md` § Acceptance п.1–3.

**FR**: FR-001, FR-003, FR-004, FR-005.

### Payload + tools (txt2img)

- [X] T007 [US1] В `app/integrations/tool_schemas.py` у `GenerateImageArgs` сделать omit: `steps: int | None = None`, `cfg_scale: float | None = None`, `sampler_name: str | None = None`, `scheduler: str | None = None`, `negative_prompt: str | None = None`, добавить `shift: float | None = None`. Пустая строка sampler/scheduler/negative трактуется как omit на резолве (не в Pydantic default Euler a).
- [X] T008 [US1] В `app/integrations/tool_definitions.py` для `generate_image`: свойство `shift` (number, не required); у `sampler_name`/`scheduler`/`steps`/`cfg_scale`/`negative_prompt` убрать зашитые default Euler a / 22 / 5.0 (omit = рецепт). `tools_for_preset_slug(slug, *, recipe=None, sd_webui_url=None)`: **копия** схем (не мутировать глобальный `TOOL_DEFINITIONS`), подставить текущие default из `recipe` (или `detect`+`recipe_for_profile` по URL хода). Сигнатуру вызовов обновить в `app/services/agent/orchestrator.py`, `app/services/agent/history_builder.py`, `app/services/llm_context.py` — передать `sd_webui_url` хода.
- [X] T009 [US1] В `app/integrations/sd_tools.py` функция `generate_image`: те же Optional + `shift: float | None = None`; перед сборкой JSON вызвать `detect_sd_backend` + `resolve_sd_recipe`; payload как сейчас плюс при `recipe.shift is not None` ключ `distilled_cfg_scale`; при anima clip_skip — `override_settings.CLIP_stop_at_last_layers = 2`; classic — **не** слать `distilled_cfg_scale` и clip-skip override. При ошибке HTTP генерации вызвать `invalidate_sd_backend_cache`. Не класть base64 в возвращаемый текст (URL как сейчас). Неизвестный семплер/расписание — пробросить понятную ошибку WebUI, не маскировать под «сеть недоступна».
- [X] T010 [P] [US1] В `register_sd_tools` (`app/integrations/sd_tools.py`) у `generate_image_tool` те же Optional-аргументы и `shift`; проброс в `generate_image`. `mcp_server.py` менять не нужно, если только регистрирует `register_sd_tools`.
- [X] T011 [US1] Точечно (без сплита оркестратора): после macros/RAG дописать `live_sd_system_suffix` к system в `app/services/agent/orchestrator.py` (оба места сборки messages), `app/services/agent/history_builder.py` (оба builder), `app/services/llm_context.py`. Текст канона: «не передавай семплер/шаги/CFG/Shift/негатив, если пользователь их не назвал — сервер применит рецепт живого WebUI».
- [X] T012 [US1] Расширить `tests/test_sd_tools.py`: mock detect neo+anima + omit → POST body содержит `sampler_name=ER SDE`, `scheduler=Beta`, `steps=32`, `cfg_scale=4`, `distilled_cfg_scale=3`, negative эталона, CLIP_stop_at_last_layers=2; mock classic → нет `distilled_cfg_scale`; explicit `sampler_name="Euler a"` на neo не подменяется.

### Промпты (txt2img)

- [X] T013 [US1] Обновить канон `docs/Sys-prompt.md` (секция txt2img) и `IMAGE_GEN_PROMPT` в `app/db/seed.py`: убрать обязательные «steps: 22, Euler a…» как единственный рецепт; вместо этого — omit семплера/шагов/CFG/Shift/негатива, если оператор их не назвал; позитивные quality-теги по-прежнему пишет ассистент, web-chat их не зашивает вместо текста пользователя. SQLite overwrite уже в `app/db/migrate.py` `_migrate_preset_prompts` — не дублировать логику, только убедиться что берёт новый `IMAGE_GEN_PROMPT`.
- [X] T014 [US1] Добавить Alembic **data**-revision `alembic/versions/` (`down_revision` = текущий head, сейчас `a1b2c3d4e5f6`): `UPDATE presets SET system_prompt=… WHERE slug='image_gen'` текстом из `app.db.seed.IMAGE_GEN_PROMPT`. Без изменения схемы таблиц. Кастомные правки слага `image_gen` в UI будут перезаписаны (как на SQLite).

**Checkpoint**: US1 независимо проверяется `pytest -q tests/test_sd_backend.py tests/test_sd_recipe.py tests/test_sd_tools.py`.

---

## Phase 4: User Story 2 - Перерисовка вложения на Neo (Priority: P1)

**Goal**: img2img на Neo с тем же рецептом anima; init по-прежнему закрепляет сервер из вложения (003).

**Independent Test**: mock img2img: init_images из вложения; omit → ER SDE/Beta/CFG4/Shift3; denoise как у текущего пресета (0.54).

**FR**: FR-002, FR-003, FR-004.

- [X] T015 [US2] В `app/integrations/tool_schemas.py` у `Img2ImgArgs` тот же omit + `shift: float | None = None`, что у txt2img. В `app/integrations/tool_definitions.py` свойства `img2img`: `shift`; убрать зашитый Euler a / 22 / 5.0. `tools_for_preset_slug` уже копирует рецепт — покрыть и img2img.
- [X] T016 [US2] В `app/integrations/img2img_service.py`: поле `shift: float | None = None` у `Img2ImgRequest`; `build_img2img_payload` добавляет `distilled_cfg_scale` только если shift не None; clip-skip override только для anima. В `app/integrations/sd_tools.py` сигнатуры `img2img` / внутренних хелперов: Optional + shift; `detect`+`resolve_sd_recipe` до payload. Init по-прежнему только с сервера (вложение / доверенный URL); в LLM не уходит base64.
- [X] T017 [P] [US2] В `app/services/img2img_tool_coalesce.py` добавить `"shift"` в `_MERGE_KEYS` (общий рецепт пакета denoise).
- [X] T018 [P] [US2] В `register_sd_tools` (`app/integrations/sd_tools.py`) у `img2img_tool` Optional + `shift`, проброс в `img2img`.
- [X] T019 [US2] Тесты payload img2img (тот же `tests/test_sd_tools.py` или рядом `tests/test_img2img_service.py`): neo+anima omit → shift в JSON; classic без `distilled_cfg_scale`; init_images непустой. Мок без живого SD.
- [X] T020 [US2] Обновить `docs/Sys-prompt.md` (секция img2img) и `IMG2IMG_PRESET_PROMPT` в `app/db/seed.py`: те же правила omit рецепта; denoise/resize_mode не ломать. `migrate.py` подхватит текст через `_migrate_preset_prompts`.
- [X] T021 [US2] Вторая data-revision Alembic **или** дополнение revision из T014, если она ещё не применялась на стенде: `UPDATE presets SET system_prompt=… WHERE slug='img2img'` из `IMG2IMG_PRESET_PROMPT`. Только данные.

**Checkpoint**: US1 и US2 независимо зелёные на mock; правило init из вложения не регрессирует.

---

## Phase 5: User Story 3 - Классический WebUI не ломается (Priority: P2)

**Goal**: тот же `SD_WEBUI_URL`, flavor=classic → старые умолчания, без обязательного Shift, без рестарта web-chat при смене программы на `.52`.

**Independent Test**: mock classic txt2img/img2img без `distilled_cfg_scale`; после invalidate/TTL повторный detect видит другой flavor.

**FR**: FR-006, FR-007.

- [X] T022 [P] [US3] Тесты в `tests/test_sd_tools.py` / `tests/test_sd_recipe.py`: flavor classic → Euler a / Simple / CFG 5 / steps 22 / негатив `SD_NEGATIVE_PROMPT`, ключа `distilled_cfg_scale` нет даже если LLM передал бы shift=None; явный shift на classic всё равно не слать, если recipe.shift is None (контракт: поле не отправлять).
- [X] T023 [US3] Тесты в `tests/test_sd_backend.py`: смена URL сбрасывает кэш; после `invalidate_sd_backend_cache` следующий `detect` снова ходит в сеть; TTL 45 с позволяет сменить Neo↔classic без рестарта процесса. Код кэша уже в T003 — здесь только покрытие и фикс, если дырка.

**Checkpoint**: классика на том же адресе не получает anima-рецепт.

---

## Phase 6: User Story 4 - Прогресс, здоровье и «загрузить модели» на Neo (Priority: P2)

**Goal**: прогрев без reload-checkpoint на neo; health показывает выбранный чекпоинт и метку neo; ложный «SD недоступен» из sysinfo/cmd-flags не появляется; прогресс как в 003.

**Independent Test**: mock warmup neo не POST reload; health detail содержит `neo ·` и selected, не `sd-models[0]`.

**FR**: FR-008, FR-009, FR-010, FR-011.

### Прогрев

- [X] T024 [US4] В `app/integrations/sd_warmup.py` `run_sd_warmup_load`: если `detect_sd_backend_async` даёт flavor=neo — **не** вызывать `reload_sd_checkpoint`; готовность = непустой `sd_model_checkpoint` из options → `mark_sd_ready`. POST `/sdapi/v1/options` для смены чекпоинта оставить. Classic — текущая цепочка options + reload. При ошибке — `invalidate_sd_backend_cache` + существующий `invalidate_sd_ready_cache`. 404 reload на neo не превращать в `RuntimeError` «SD не готов».
- [X] T025 [US4] В `app/api/config_api.py` (`POST /sd-warmup`, `GET /sd-ready`, `POST /sd-models/select`): HTTP 502 только если options/сеть реально недоступны, не из‑за отсутствия reload. Обновить docstring («reload-checkpoint» не обязателен на Neo). Маршруты и JSON-поля не менять.
- [X] T026 [US4] Дополнить `tests/test_sd_warmup.py`: neo → в `calls` нет `reload-checkpoint`, `mark_sd_ready` вызван; classic → reload есть (сохранить смысл `test_run_sd_warmup_load_reload_only`); 404 reload не даёт 502, если options вернул checkpoint.

### Health

- [X] T027 [US4] В `app/services/health_service.py` `_probe_sd`: имя модели из `options.sd_model_checkpoint`, **не** `sd-models[0]`. `detail`: при neo префикс `neo · {selected}` (пример контракта: `neo · animaOfficial_preview3Base.safetensors [14fffe8ad5]`); иначе selected или count. `extra`: `flavor`, `version`, `preset`, `checkpoint`, `checkpoints`. Не вызывать cmd-flags. Падение sysinfo **не** ставит `status=unavailable`, если `GET /sdapi/v1/sd-models` успешен. `app/integrations/sd_health.py` (`check_sd_available`) оставить проверкой списка моделей; не добавлять туда cmd-flags.
- [X] T028 [P] [US4] Тесты `_probe_sd` в `tests/test_health.py` (или новый `tests/test_health_service.py`, как в `quickstart.md`): mock models[0]=чужой, options selected=`animaOfficial_preview3Base…` → detail содержит selected и `neo`; extra.flavor=`neo`; mock sysinfo 500 + sd-models 200 → status ok, не unavailable.

### Прогресс

- [X] T029 [US4] Не переписывать `app/integrations/sd_progress.py` / preview, если `GET /sdapi/v1/progress` уже зовётся во время txt2img/img2img (003). Проверить вызов из `sd_tools.py` на обоих путях; если ветка img2img/txt2img обходит progress — починить точечно. Live-превью по-прежнему за `SD_PREVIEW_ENABLED`. Тест только если чинили регресс (`tests/test_sd_progress.py`).

**Checkpoint**: warmup+health на mock соответствуют контракту; прогресс не сломан.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: документация после кода, зелёный pytest, рестарт только web-chat.

- [X] T030 [P] Документировать `SD_WEBUI_FLAVOR` и `SD_NEO_*` в `README.md` (секция env/SD), не меняя смысл классических `SD_*`.
- [X] T031 [P] Обновить `docs/HANDBOOK.md` после поведения (автодетект, рецепт anima, shift=`distilled_cfg_scale`, прогрев neo, health selected). Конституция: spec уже есть — handbook в том же ходе implement.
- [X] T032 В `specs/README.md` статус 005: `tasks` → после закрытия всех `[X]` и quickstart — `закрыта` не ставить в этом таске; здесь только «implement в работе» если нужно. Не начинать фичу 006.
- [X] T033 Прогнать `ruff check app tests` и `pytest -q tests/test_sd_backend.py tests/test_sd_recipe.py tests/test_sd_tools.py tests/test_sd_warmup.py tests/test_health.py tests/test_health_ops_fields.py` плюс существующие `tests/test_sd_*.py` / agent SD-related. Не ставить `WEB_CHAT_TEST_CLEANUP_LIVE`. Регрессий моста галереи не чинить деплоем на Neo (FR-013: ошибка «мост недоступен» ок). Upscale — существующий список апскейлеров (FR-012), без нового API.
- [X] T034 После кода: `./restart.sh` (или `restart.sh dev`). Не рестартить LLM/SD на `.37`/`.52`.
- [X] T035 Ручная приёмка по `specs/005-forge-neo-webui/quickstart.md` § «Живой Neo» и § Acceptance (чат). Стоп-условия quickstart — блокеры закрытия фичи. Закрыто 2026-08-14: пресет `image_gen`, omit рецепта в tool call; `sd_params` трёх PNG содержат одновременно `Sampler: ER SDE`, `Schedule type: Beta`, `CFG scale: 4.0`, `Shift: 3.0`; health `ok` / `extra.flavor=neo`.

---

## Координатор (LXC, лимит 1–2 воркера)

Использовать при `/speckit-implement`. Не запускать второго координатора. `[X]` только после проверки файлов (и pytest, если задача про тест).

### Дорожки файлов (чтобы не писать в один файл)

| Воркер | Зона | Файлы |
|--------|------|--------|
| A | детект, рецепт, payload, промпты, tools | `app/config.py`, `app/integrations/sd_backend.py`, `app/integrations/sd_recipe.py`, `app/integrations/sd_tools.py`, `app/integrations/img2img_service.py`, `app/integrations/tool_schemas.py`, `app/integrations/tool_definitions.py`, `app/services/agent/orchestrator.py`, `app/services/agent/history_builder.py`, `app/services/llm_context.py`, `app/db/seed.py`, `docs/Sys-prompt.md`, `alembic/versions/*`, `tests/test_sd_backend.py`, `tests/test_sd_recipe.py`, `tests/test_sd_tools.py` |
| B | прогрев, health | `app/integrations/sd_warmup.py`, `app/api/config_api.py`, `app/services/health_service.py`, `tests/test_sd_warmup.py`, `tests/test_health.py` |

`.env.example` / `README.md` / `HANDBOOK.md` — кто свободен, не параллелить один файл.

### Порядок для координатора

1. Один воркер: Phase 1 + Phase 2 (T001–T006). СТОП, пока foundation не `[X]`.
2. Если 2 воркера: A берёт US1 (T007–T014), B берёт US4 (T024–T029). US4 не зависит от payload.
3. После US1: воркер A — US2 (T015–T021), затем US3 (T022–T023).
4. Слить: Phase 7 (T030–T035) одним воркером.
5. Resume: явный диапазон T, следующая задача, известный долг, снова 1–2.

Не параллелить A и B на `sd_tools.py` / `config.py`.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: сразу
- **Foundational (Phase 2)**: после Setup — **блокирует** все US
- **US1 (Phase 3)**: после Phase 2 — MVP
- **US2 (Phase 4)**: после Phase 2; practically после US1 из‑за тех же tools/omit
- **US3 (Phase 5)**: после US1 payload (нужен classic-тест на тот же builder)
- **US4 (Phase 6)**: после Phase 2; параллельно US1, если второй воркер
- **Polish**: после нужных US

### User Story Dependencies

- **US1 (P1)**: после Phase 2 — нет зависимости от US2–4
- **US2 (P1)**: после Phase 2; разделяет omit/shift с US1 (`tool_schemas.py`) — не стартовать параллельно US1
- **US3 (P2)**: после US1
- **US4 (P2)**: после Phase 2; файлы не пересекаются с US1

### Within Each User Story

- Модуль профиля/рецепта уже в Phase 2
- Схемы tools → payload → MCP → suffix/промпты
- Тесты сразу после кода истории
- История закрыта до следующей, кроме пары US1∥US4

### Parallel Opportunities

- T002 ∥ T001 после согласования имён (T002 только `.env.example`)
- T004 ∥ T005 (тесты backend vs модуль recipe) — осторожно: T005 не зависит от T004, T006 зависит от T005
- T010 ∥ T011 после T009 (MCP vs suffix), если не трогать одни и те же вызовы `generate_image`
- T017 ∥ T018 после T016
- T022 ∥ T023
- T026 ∥ T028 после своих impl
- T030 ∥ T031
- **Истории**: US1 ∥ US4 после Phase 2 (разные файлы)

---

## Parallel Example: после Foundation

```text
Воркер A: T007 → T008 → T009 → T010/T011 → T012 → T013 → T014
Воркер B: T024 → T025 → T026 и T027 → T028 → T029
```

Не запускать третьего воркера. Не давать двоим `sd_tools.py`.

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 + Phase 2
2. Phase 3 (US1)
3. **STOP**: `pytest -q tests/test_sd_backend.py tests/test_sd_recipe.py tests/test_sd_tools.py`
4. На живом Neo — quickstart п. «нарисуй красное яблоко» (можно до US4, но прогрев может ещё 502)

### Incremental Delivery

1. Setup + Foundational
2. US1 txt2img Neo → MVP
3. US2 img2img
4. US3 classic regression tests
5. US4 warmup + health (можно раньше, параллельно US1)
6. Polish + `./restart.sh` + quickstart acceptance

### Parallel Team Strategy

См. «Координатор». Два человека/агента максимум: A (payload+промпты), B (прогрев+health).

---

## Notes

- [P] = другой файл, нет зависимости от незакрытой задачи
- [USn] обязателен в фазах историй
- Коммиты только по явной просьбе оператора
- pytest не бьёт `:7860`; ручная приёмка — quickstart
- Избегать: зашить anima в классические `SD_*`; вызов cmd-flags; сплит оркестратора; деплой sd-bridge на Neo
