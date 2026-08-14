# Quickstart: 006-ops-hygiene

Приёмка после implement. Не ставить `WEB_CHAT_TEST_CLEANUP_LIVE`. LLM и SD не рестартить.

## Prerequisites

- `systemctl is-active web-chat` → `active`
- venv: `cd /root/web-chat && source .venv/bin/activate`

## Автотесты

```bash
cd /root/web-chat && source .venv/bin/activate
pytest -q tests/test_cleanup_service.py tests/test_generated_media.py tests/test_ws_system_events.py tests/test_ws_busy_acquire.py tests/test_trusted_internal.py
# плюс тесты auth прогрева, имя файла — как в tasks.md
```

Ожидание: зелёный прогон, без обращения к `:7860`.

## Диск превью

```bash
# имитация «после retention»: пустой generated
ls -ld /root/web-chat/data/generated/thumbs
# каталог есть (создан стартом или тестом)

# после генерации в журнале нет:
#   Ошибка миниатюры ... No such file or directory: 'data/generated/thumbs/
journalctl -u web-chat --since "5 min ago" | grep -i 'Ошибка миниатюры' || echo "no thumb ERROR"
```

## Прогрев loopback

```bash
curl -sS -o /tmp/warmup.json -w "%{http_code}\n" \
  -X POST http://127.0.0.1:8090/api/sd-warmup \
  -H 'Content-Type: application/json' -d '{}'
# не 401 (ожидание 200 при живом SD)

curl -sS -o /tmp/warmup2.json -w "%{http_code}\n" \
  -X POST http://127.0.0.1:8090/api/config/sd-warmup \
  -H 'Content-Type: application/json' -d '{}'
# тот же класс ответа, не 401
```

## Acceptance (чат)

1. Пресет «Генерация с нуля»: «нарисуй красное яблоко». Сразу после первого «Отправить» повторно нажать кнопку / Enter — второго пузыря пользователя нет, в `journalctl` нет двух `user_message` / пачки `busy` от этого жеста.
2. Дождаться PNG.
3. Пока ассистент ещё пишет текст хода — ввести следующую фразу и отправить.
4. Видно предупреждение «Уже выполняется генерация» (или эквивалент); текст снова в поле; ложного второго user-пузыря нет; первая картинка/ход доходят до конца.
5. После завершения хода — повторная отправка той же фразы проходит.
6. В `journalctl` за этот ход нет ERROR миниатюры про отсутствующий `thumbs/`.

## Стоп-условия

- ERROR миниатюры после рестарта + генерации — фича не принята (SC-001).
- Вторая реплика исчезла из поля и осталась ложным пузырём — не принято (SC-002).
- Двойной клик «Отправить» до пузыря ассистента даёт второй ход или пачку `busy` в журнале — не принято (SC-005).
- `curl` с 127.0.0.1 на `/api/sd-warmup` → 401 при живом сервисе — не принято (SC-003).
