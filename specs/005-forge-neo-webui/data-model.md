# Data model: 005-forge-neo-webui

Новых таблиц нет. Ниже — сущности времени выполнения и поля, которые уже есть у медиа.

## SdBackendProfile (in-memory)

Профиль живого WebUI на `SD_WEBUI_URL` (или override хода).

| Поле | Смысл | Правила |
|------|--------|---------|
| `flavor` | `neo` \| `classic` | sysinfo `Version=neo` или fallback sd-modules+нет reload |
| `version` | строка из sysinfo (`neo` / иное) | пусто на classic, если нет sysinfo |
| `preset` | `anima` \| `other` | только при `neo`; иначе `other` |
| `checkpoint` | `sd_model_checkpoint` | выбранный, не первый из списка |
| `supports_reload_checkpoint` | bool | `false` на neo |

Кэш: `{base_url: (profile, expires_monotonic)}`, TTL 45 с. Не персистится.

## SdRecipe

Умолчания генерации для профиля.

| Поле | Classic (стенд) | Neo + anima/Qwen |
|------|-----------------|------------------|
| `steps` | `SD_STEPS` (22) | `SD_NEO_STEPS` (32) |
| `sampler_name` | `SD_SAMPLER` (`Euler a`) | `SD_NEO_SAMPLER` (`ER SDE`) |
| `scheduler` | `SD_SCHEDULE_TYPE` (`Simple`) | `SD_NEO_SCHEDULE_TYPE` (`Beta`) |
| `cfg_scale` | `SD_CFG_SCALE` (5.0) | `SD_NEO_CFG_SCALE` (4.0) |
| `shift` | `null` (поле не слать) | `SD_NEO_SHIFT` (3.0) |
| `width` / `height` | `SD_WIDTH` / `SD_HEIGHT` | те же 1024, пока не задано иное |
| `negative_prompt` | `SD_NEGATIVE_PROMPT` | `SD_NEO_NEGATIVE_PROMPT` (эталон оператора) |
| `clip_skip` | не слать | 2 через override_settings |

Переопределение: любое явно переданное tool-поле побеждает. Пустой `negative_prompt` = рецепт, не «без негатива».

## GenerationPayload (к WebUI)

Расширение текущего JSON txt2img/img2img:

- как сейчас: prompt, negative_prompt, steps, width, height, cfg_scale, sampler_name, scheduler, seed, n_iter, batch_size, tiling, restore_faces, (img2img: init_images, denoising_strength, resize_mode);
- **если** `shift is not null`: `distilled_cfg_scale` = shift;
- **если** anima clip_skip: `override_settings.CLIP_stop_at_last_layers` = 2.

Init img2img по-прежнему закрепляет сервер (003). В LLM по-прежнему только URL ассета.

## MediaAsset (без миграции колонок)

Уже есть `sd_prompt`, `sd_negative`, `sd_params`. В `sd_params` / png-info после Neo должны читаться Sampler, Schedule type, CFG scale, Shift — отдельных колонок не добавляем.

## Preset (данные, не схема)

Слаги `image_gen`, `img2img`: текст `system_prompt` из `app/db/seed.py`. SQLite — существующий overwrite в `migrate.py`. Postgres — Alembic **data** revision `UPDATE presets SET system_prompt=…`. Кастомные правки этих двух слагов в UI будут перезаписаны (как на SQLite сегодня).

## Инварианты

1. Один URL → один актуальный профиль; смена программы на хосте SD подхватывается после истечения TTL без рестарта web-chat.
2. `flavor=classic` ⇒ в теле генерации нет `distilled_cfg_scale`.
3. `flavor=neo` + рецепт anima ⇒ Shift уходит, даже если LLM не передал `shift`.
4. Модули WebUI (VAE, text encoder): web-chat **не заливает** файлы на диск SD. Перед txt2img/img2img на Neo при рассинхроне (XL-чекпоинт + активные qwen-модули или наоборот) выставляет `forge_additional_modules` из слота самого WebUI (`forge_additional_modules_xl` / `_anima`).
5. Профиль и рецепт не пишутся в Postgres/SQLite.
