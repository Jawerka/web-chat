# Quickstart: 004-auth-and-ops

Без рестарта сервисов.

## Acceptance

1. `curl -sf http://127.0.0.1:8090/api/health` — JSON, на живом стенде `status`/`llm`/`sd` = `ok`.
2. `curl -sf -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8090/` — `302` при включённом входе без cookie.
3. `systemctl is-active web-chat postgresql@16-main web-chat-cleanup.timer` — `active` / `active` / `active` (timer может быть `active` waiting).
4. `ip -br a | grep wg` — интерфейс VPN, если поднят; отсутствие не валит локальный LAN.
5. Контракты `contracts/auth-ops.md` и `health.json` на месте.
6. `.env` и `app/` не менялись этой фичей.

Следующая работа после закрытия 004 — новая фича поверх baseline (`/speckit-specify`), не AUDIT в этом реестре.
