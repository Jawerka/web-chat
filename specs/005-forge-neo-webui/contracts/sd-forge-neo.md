# Контракт: Forge Neo и классический WebUI

Поля JSON, enum и примеры — английские. Пояснения — русские.

## Профиль (внутренний, не публичный REST)

Детект (порядок):

1. Если `SD_WEBUI_FLAVOR` ∈ {`neo`,`classic`} — взять его.
2. Иначе `GET /internal/sysinfo` → `Version` ≈ `neo` ⇒ `neo`.
3. Иначе если `GET /sdapi/v1/sd-modules` успешен и `POST /sdapi/v1/reload-checkpoint` даёт 404 ⇒ `neo`.
4. Иначе `classic`.

Не вызывать `GET /sdapi/v1/cmd-flags` (на Neo 500).

Пресет `anima` | `other`: при `flavor=neo` — только если имя `sd_model_checkpoint` содержит `anima` или `qwen` (без регистра). Устаревший `forge_preset=anima` при XL-чекпоинте **не** даёт `anima`.

Перед `txt2img` / `img2img` на Neo: если активные `forge_additional_modules` противоречат чекпоинту (XL + qwen или anima без qwen), `POST /sdapi/v1/options` с `forge_additional_modules` из слота WebUI (`forge_additional_modules_xl` / `forge_additional_modules_anima`). Файлы на диск SD не заливаются.

## Генерация

Тот же URL, что в 003: `POST {SD_WEBUI_URL}/sdapi/v1/txt2img` и `.../img2img`.

### Добавка Neo

```json
{
  "prompt": "score 8, a red apple on a table",
  "negative_prompt": "score 1, score 2, score 3, blurry, worst quality, low quality, bad anatomy, jpeg, jpeg artifacts, signature, watermark, censored, bar censor, logo",
  "steps": 32,
  "width": 1024,
  "height": 1024,
  "cfg_scale": 4.0,
  "distilled_cfg_scale": 3.0,
  "sampler_name": "ER SDE",
  "scheduler": "Beta",
  "seed": 1020301290,
  "n_iter": 1,
  "batch_size": 1,
  "override_settings": {
    "CLIP_stop_at_last_layers": 2
  }
}
```

Classic: **без** `distilled_cfg_scale` и без обязательного clip-skip override.

Ожидаемый фрагмент сведений Neo: `Sampler: ER SDE, Schedule type: Beta, CFG scale: 4, Shift: 3`.

Progress: по-прежнему `GET /sdapi/v1/progress` → WS `progress` (003). На Neo endpoint жив.

## Tools (LLM / MCP)

Имена функций без изменений: `generate_image`, `img2img`.

Новое / изменённое свойство:

| Поле | Тип | Обязательно | Смысл |
|------|-----|-------------|--------|
| `shift` | number | нет | Shift / distilled CFG; omit = рецепт профиля |

Omit также: `sampler_name`, `scheduler`, `steps`, `cfg_scale`, `negative_prompt` — сервер подставляет рецепт. Явное значение побеждает.

`img2img` coalesce: ключ `shift` входит в набор «общий рецепт пакета».

## Health `GET /api/health`

`services[]` элемент `id=sd`:

- `status`: `ok`, если список моделей доступен (как сейчас). Sysinfo/cmd-flags ошибки **не** переводят в `unavailable`.
- `detail`: `{versionOrFlavor} · {selectedCheckpoint}` например `neo · animaOfficial_preview3Base.safetensors [14fffe8ad5]`. Не `sd-models[0]`.
- `extra` (пример):

```json
{
  "flavor": "neo",
  "version": "neo",
  "preset": "anima",
  "checkpoint": "animaOfficial_preview3Base.safetensors [14fffe8ad5]",
  "checkpoints": 3
}
```

## Прогрев

| Действие | Classic | Neo |
|----------|---------|-----|
| `POST /sdapi/v1/options` `{sd_model_checkpoint}` | да | да |
| `POST /sdapi/v1/reload-checkpoint` | да | **не вызывать**; 404 не есть отказ готовности |
| Готовность | кэш после reload | кэш после непустого selected checkpoint |

Публичные маршруты: `POST /api/sd-warmup` и `POST /api/config/sd-warmup` (один handler); также `GET /api/sd-ready`, `POST /api/sd-models/select`. Ответ 502 только если options/сеть реально недоступны, не из‑за отсутствия reload. Loopback без cookie на путях прогрева — не 401 (см. 006-ops-hygiene).

## Мост галереи

Без изменений: `POST /api/sd-bridge/import`. На текущем Neo `/web-chat-bridge/ping` → 404 → понятная ошибка моста. Генерация из чата не зависит от моста.

## Конфиг (имена из `.env.example`)

Существующие: `SD_WEBUI_URL`, `SD_SAMPLER`, `SD_SCHEDULE_TYPE`, `SD_CFG_SCALE`, `SD_STEPS`, `SD_NEGATIVE_PROMPT`, `SD_WIDTH`, `SD_HEIGHT`.

Новые:

| Переменная | Default | Смысл |
|------------|---------|--------|
| `SD_WEBUI_FLAVOR` | `auto` | `auto` \| `neo` \| `classic` |
| `SD_NEO_SAMPLER` | `ER SDE` | |
| `SD_NEO_SCHEDULE_TYPE` | `Beta` | |
| `SD_NEO_CFG_SCALE` | `4.0` | |
| `SD_NEO_SHIFT` | `3.0` | → `distilled_cfg_scale` |
| `SD_NEO_STEPS` | `32` | |
| `SD_NEO_NEGATIVE_PROMPT` | эталонный негатив оператора | |

Классические `SD_*` **не** менять на anima: это умолчания при flavor=classic.
