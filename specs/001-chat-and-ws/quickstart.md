# Quickstart: 001-chat-and-ws

Проверка as-is, без деплоя. Не рестартить сервис.

## Пререквизиты

- UI: `http://127.0.0.1:8090/` или LAN URL из `PUBLIC_BASE_URL`
- При `AUTH_ENABLED` — сессия оператора

## Acceptance

1. `curl -sf -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8090/` → `200` (или `302` на login).
2. `curl -sf http://127.0.0.1:8090/api/health` → JSON, `status` присутствует.
3. Файлы контракта существуют: `specs/001-chat-and-ws/contracts/chat-ws.md`.
4. Ручной (если оператор у экрана): открыть `/`, создать беседу, отправить «привет» без tools — есть стрим текста.
5. Ручной: F5 во время длинного хода (если доступен) — `connected` с признаком in_progress.
6. `GET /macros` отдаёт HTML редактора alias.

Код `app/` и `static/` не должен отличаться от состояния до фичи.
