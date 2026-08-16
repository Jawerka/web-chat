# Research: 005-forge-neo-webui

Пробы на стенде 2026-08-14, `http://192.168.88.52:7860/`.

## Решение: как отличить Neo от классики

- **Decision**: профиль WebUI = `GET {base}/internal/sysinfo` → поле `Version` (строка `neo`, без учёта регистра) ⇒ flavor `neo`; иначе `classic`. Кэш в памяти процесса, ключ = нормализованный URL, TTL 45 с. Сброс кэша при ошибке генерации/прогрева и при смене URL. Опциональный override `SD_WEBUI_FLAVOR=auto|neo|classic` (дефолт `auto`) только если детект недоступен.
- **Rationale**: sysinfo на Neo отвечает 200 и явно пишет `Version: neo` (совпадает с карточкой PNG). Не требует OpenAPI. TTL закрывает FR-007 (смена программы на `.52` без рестарта web-chat).
- **Alternatives considered**:
  - Только `SD_WEBUI_FLAVOR` в `.env` — ломает «дополнительно на том же адресе» и требует рестарта.
  - Эвристика «есть `distilled_cfg_scale` в OpenAPI» — тяжелее и ложно срабатывает на новых Forge.
  - `GET /sdapi/v1/cmd-flags` — на Neo **500** `ResponseValidationError`; использовать нельзя (FR-011).
  - 404 на `/sdapi/v1/reload-checkpoint` как единственный признак — хрупко, годится лишь как запасной hint вместе с `GET /sdapi/v1/sd-modules`.

Запасной детект, если sysinfo нет: `sd-modules` 200 **и** `reload-checkpoint` 404 → `neo`.

## Решение: когда применять эталон anima

- **Decision**: рецепт оператора (ER SDE / Beta / CFG 4 / Shift 3 / 32 шага / clip skip 2 / негатив из карточки) применяется, если flavor=`neo` **и** имя выбранного чекпоинта содержит `anima` или `qwen` (без учёта регистра). Устаревший `forge_preset=anima` при XL/SDXL-чекпоинте (например `novaFurryXL`) **не** даёт preset=`anima`. Иначе при `neo` всё равно передаём Shift (см. ниже), но не подменяем семплер/шаги на ER SDE. При `classic` — текущие `SD_SAMPLER` / `SD_SCHEDULE_TYPE` / `SD_CFG_SCALE` / `SD_STEPS` / `SD_NEGATIVE_PROMPT`, **без** поля Shift.
- **Rationale**: FR-003 привязан к Neo+anima/Qwen по **фактическому** чекпоинту; на стенде `disable_modules_auto_swap` оставлял Qwen VAE на XL → cyan PNG. Имя чекпоинта надёжнее UI-preset.
- **Alternatives considered**: всегда anima при любом Neo (сломает Flux/SDXL на Neo); доверять только `forge_preset` (ломает при stale preset + auto-swap off).

## Решение: куда встроить Shift

- **Decision**: Shift оператора = JSON-поле WebUI `distilled_cfg_scale` в `POST /sdapi/v1/txt2img` и `img2img`. В tools/MCP аргумент **`shift`** (number). В payload классики поле **не отправлять**. `hr_distilled_cfg` не трогаем (hires вне scope).
- **Rationale**: карточка Neo пишет `Shift: 3.0` при `distilled_cfg_scale: 3`; OpenAPI поле есть; пробный txt2img 200. Имя `shift` совпадает с языком оператора; в API контракте поле WebUI остаётся английским `distilled_cfg_scale`.
- **Alternatives considered**: `override_settings` — нет ключа Shift; отдельный tool — лишний; всегда слать 3.5 (дефолт OpenAPI) — не эталон оператора.

Clip skip 2 для anima: `override_settings.CLIP_stop_at_last_layers = 2` только в anima-рецепте. RNG / beta alpha-beta не дублируем (Assumption спеки: уже в Neo).

Модули VAE/text encoder не пересылаем и не сбрасываем: источник — WebUI `forge_additional_modules`.

## Решение: явные аргументы vs умолчания схемы

- **Decision**: в Pydantic tools поля `sampler_name`, `scheduler`, `steps`, `cfg_scale`, `shift`, `negative_prompt` допускают omit (`None` / пустой негатив = «взять рецепт»). Резолвер `resolve_sd_recipe(profile, explicit)` подставляет рецепт **только** в незаданные поля. `tools_for_preset_slug` копирует схемы и подставляет **текущие** default'ы рецепта (не мутирует глобальный `TOOL_DEFINITIONS`). Системный промпт: «не передавай семплер/шаги/CFG/Shift/негатив, если пользователь их не назвал — сервер применит рецепт живого WebUI»; плюс короткий suffix на ход: `Live SD: neo anima · ER SDE / Beta / CFG 4 / Shift 3 / 32`. Канон — `docs/Sys-prompt.md` → `seed.py` / `migrate.py` + Alembic UPDATE для Postgres.
- **Rationale**: сейчас схема всегда подставляет Euler a / 22 / CFG 5 **до** вызова SD, поэтому эталон anima недостижим даже при живом Neo (txt2img на Neo при этом 200 — «не работает» = не тот рецепт + ложный прогрев). FR-004: явное значение побеждает.
- **Alternatives considered**: эвристика «если пришло ровно Euler a+22 — считать omit» — сломает явную просьбу Euler на Neo; зашить anima в `.env` вместо классики — нарушит FR-006.

## Решение: прогрев на Neo

- **Decision**: при flavor=`neo` не вызывать `POST /sdapi/v1/reload-checkpoint` (404). Считать готовым, если `GET /sdapi/v1/options` вернул непустой `sd_model_checkpoint`; `mark_sd_ready`. POST options для смены чекпоинта оставляем. При `classic` — текущая цепочка options + reload.
- **Rationale**: FR-008; на стенде reload 404, модель уже в VRAM, txt2img 200.
- **Alternatives considered**: трактовать 404 как фатал (текущее поведение, ломает «загрузить модели»); dummy txt2img для прогрева — долго и против текущего warmup без генерации.

## Решение: здоровье

- **Decision**: имя модели — `options.sd_model_checkpoint`, не `sd-models[0]`. В `detail` префикс `neo · ` при flavor neo. `extra`: `flavor`, `version`, `checkpoint`, `preset`. `GET /sdapi/v1/cmd-flags` не вызывать. Падение sysinfo не делает SD `unavailable`, если `sd-models` жив.
- **Rationale**: FR-009 / FR-011; сейчас health показывает `anima_baseV10`, хотя выбран `animaOfficial_preview3Base`.
- **Alternatives considered**: оставить models[0] — прямо противоречит спеке.

## Решение: мост галереи и upscale

- **Decision**: мост не деплоить на Neo в этой фиче (`/web-chat-bridge/ping` сейчас 404). Импорт галереи — как в 003: ошибка «мост недоступен». Upscale — существующий `GET /sdapi/v1/upscalers` (на Neo список есть).
- **Rationale**: FR-012 / FR-013; scope спеки.
- **Alternatives considered**: ставить extension через CIFS `/root/reforge-ext` — отдельная операционная задача.

## Решение: тесты и живой стенд

- **Decision**: pytest с mock httpx/requests; не бить `:7860` из тестов. Ручная приёмка — quickstart против живого Neo.
- **Rationale**: конституция VI / HANDBOOK §14.4; не `WEB_CHAT_TEST_CLEANUP_LIVE`.
- **Alternatives considered**: live pytest на production SD — запрещено.
