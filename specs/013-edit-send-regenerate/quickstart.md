# Quickstart: 013-edit-send-regenerate

Приёмка после implement. Не ставить `WEB_CHAT_TEST_CLEANUP_LIVE`. LLM и SD не рестартить.

## Prerequisites

- `systemctl is-active web-chat` → `active`
- venv: `cd /root/web-chat && source .venv/bin/activate`
- Обновить страницу чата (Ctrl+F5) после деплоя JS

## Автотесты

```bash
cd /root/web-chat && source .venv/bin/activate
pytest -q tests/test_edit_resend_regenerate.py
```

Ожидание: зелёный прогон, без LLM/SD.

## Ручная приёмка edit→Send

1. Открыть беседу с user-сообщением и ответом (можно после cancelled img2img).
2. Правка user-реплики → изменить текст → «Отправить».
3. В «Журнале» UI: `Редактирование user …` **и** `Перегенерация user …`.
4. Хвост после реплики снят; идёт новый ход (waiting / img2img).
5. Нет возврата только старого cancelled-пузыря через ~2 с sync без новой генерации.

## Регрессия двойного Send (006)

1. Новая реплика → быстро двойной клик «Отправить» до появления ответа.
2. Второй клик не создаёт второй ход; нет пачки «занято» в журнале.

## Регрессия 012

- Отправка во время sync-тика — waiting не схлопывается (см. quickstart 012).
