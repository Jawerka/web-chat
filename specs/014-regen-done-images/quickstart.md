# Quickstart: 014-regen-done-images

Приёмка после implement. Не ставить `WEB_CHAT_TEST_CLEANUP_LIVE`. LLM и SD не рестартить.

## Prerequisites

- `systemctl is-active web-chat` → `active`
- venv: `cd /root/web-chat && source .venv/bin/activate`
- Обновить страницу чата (Ctrl+F5) после деплоя JS

## Автотесты

```bash
cd /root/web-chat && source .venv/bin/activate
pytest -q tests/test_regen_done_images.py tests/test_edit_resend_regenerate.py
```

Ожидание: зелёный прогон, без LLM/SD. 013-контракт не сломан.

## Ручная приёмка: regenerate img2img без F5

1. Беседа с user-репликой и ответом, где есть изображение (img2img или txt2img).
2. Кнопка «Перегенерировать» на этой user-реплике (без режима правки).
3. В «Журнале»: `Перегенерация user …`; во время хода сетка может расти (WS image).
4. После завершения хода **без F5**: в пузыре ассистента видны новые картинки.
5. Нет второго `Перегенерация пропущена` сразу после done.
6. F5: тот же набор картинок (регрессия сохранения).

## Ручная приёмка: Edit+Send

1. Правка той же user-реплики → Send (013).
2. Ход стартует (журнал «Редактирование» + «Перегенерация»).
3. После done картинки видны без F5 — как в сценарии кнопки.

## Регрессия обычного Send (012)

1. Новая реплика с просьбой нарисовать / img2img.
2. После done сетка видна без F5.
3. Отправка во время sync-тика — waiting не схлопывается (quickstart 012).
