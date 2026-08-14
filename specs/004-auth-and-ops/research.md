# Research: 004-auth-and-ops

## Решение: cookie-сессия, не Redis

- **Decision**: signed cookie сессии; Redis не используется.
- **Rationale**: один процесс uvicorn, один оператор.
- **Alternatives considered**: Redis sessions (HANDBOOK: только при нескольких воркерах).

## Решение: WireGuard instead of Tailscale

- **Decision**: remote = `wg-home` `10.99.99.9`; Tailscale retired 2026-08-02.
- **Rationale**: AGENTS.md / факт хоста.
- **Alternatives considered**: вернуть Tailscale (запрещено текущей эксплуатацией).

## Решение: trusted internal авто из URL зависимостей

- **Decision**: IP из `LLM_BASE_URL`, `SD_WEBUI_URL`, плюс `TRUSTED_INTERNAL_IPS`.
- **Rationale**: vision без cookie.
- **Alternatives considered**: публичные медиа без auth (хуже при AUTH_ENABLED).
