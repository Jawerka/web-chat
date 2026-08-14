# Quickstart: 005-forge-neo-webui

Приёмка после implement. Не гонять live pytest с `WEB_CHAT_TEST_CLEANUP_LIVE`. LLM и SD не рестартить.

## Prerequisites

- web-chat: `systemctl is-active web-chat` → `active`
- На `SD_WEBUI_URL` (стенд `http://192.168.88.52:7860`) запущен Forge Neo, модель anima загружена
- venv: `cd /root/web-chat && source .venv/bin/activate`

## Автотесты (без живого SD)

```bash
cd /root/web-chat && source .venv/bin/activate
pytest -q tests/test_sd_backend.py tests/test_sd_recipe.py tests/test_sd_tools.py tests/test_sd_warmup.py tests/test_health_service.py
```

Ожидание: зелёный прогон. Новые тесты мокают sysinfo/options/txt2img.

Если `test_health_service.py` ещё не существует к моменту implement — достаточно файла, который покрывает `_probe_sd` (имя может совпасть с уже принятым в tasks).

## Живой Neo

```bash
# 1) Версия neo
curl -sf http://192.168.88.52:7860/internal/sysinfo | python3 -c 'import json,sys; print(json.load(sys.stdin).get("Version"))'
# → neo

# 2) Выбранный чекпоинт (не первый из списка)
curl -sf http://192.168.88.52:7860/sdapi/v1/options | python3 -c 'import json,sys; print(json.load(sys.stdin).get("sd_model_checkpoint"))'

# 3) Health web-chat показывает тот же чекпоинт и метку neo
curl -sf http://127.0.0.1:8090/api/health | python3 -c 'import json,sys; d=json.load(sys.stdin); sd=[s for s in d["services"] if s["id"]=="sd"][0]; print(d.get("sd"), sd.get("detail"), sd.get("extra"))'
```

Ожидание: `sd` не `unavailable`; в `detail` есть `neo` и имя `animaOfficial_preview3Base` (или актуальный selected); `extra.flavor` = `neo`.

```bash
# 4) Прогрев не 502 из-за reload (оба URL валидны; loopback без cookie — не 401)
curl -sS -X POST http://127.0.0.1:8090/api/sd-warmup -H 'Content-Type: application/json' -d '{}' | python3 -m json.tool
curl -sS -X POST http://127.0.0.1:8090/api/config/sd-warmup -H 'Content-Type: application/json' -d '{}' | python3 -m json.tool
```

Ожидание: `ok` / ready, не текст про 404 reload-checkpoint; не HTTP 401.

## Acceptance (чат)

1. Пресет «Генерация с нуля». Сообщение без указания семплера: «нарисуй красное яблоко на столе».
2. В чате появляется PNG.
3. Сведения (png-info / `sd_params`) содержат **одновременно** `Sampler: ER SDE`, `Schedule type: Beta`, `CFG scale: 4`, `Shift: 3`.
4. Пресет «Перерисовка»: вложение + «перерисуй фон» → новое изображение; init — вложение.
5. Контракт `contracts/sd-forge-neo.md` актуален.

Опционально (если на `.52` временно поднят классический WebUI): шаг 1 даёт картинку **без** обязательного `Shift: 3` в сведениях.

## Стоп-условия

- Health `ok`, но сведения Euler a / без Shift при незаданном рецепте — фича не принята (SC-002).
- Прогрев 502 при живом txt2img на Neo — не принято (SC-006).
- pytest ходит на `:7860` — нарушение изоляции.
