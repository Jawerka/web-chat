# Контракт auth, health, ops (as-is)

## Auth REST `/api/auth`

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/login` | cookie сессии |
| POST | `/logout` | сброс cookie |
| POST | `/change-password` | смена пароля |
| GET | `/me` | текущий пользователь |

Cookie: `webchat_session` (SameSite=Lax; Chrome booru читает её).

## Health

- `GET /api/health` JSON: `status`, `llm`, `sd`, `timeouts_ok`, `services[]`
- `GET /health` HTML дашборд
- `GET /api/health/logs` журнал
- `GET /api/config` публичные лимиты, `auth_enabled`, URL

## Сеть стенда

| Интерфейс | Адрес |
|-----------|--------|
| LAN | `192.168.88.38:8090` |
| WireGuard | `10.99.99.9:8090` (`PUBLIC_BASE_URL_VPN`) |
| MCP | `:8091` |
| Postgres | `127.0.0.1:5432` |

## Службы

- `web-chat.service` — uvicorn `app.main:app --host 0.0.0.0 --port 8090`
- `web-chat-cleanup.timer` — daily retention
- `postgresql@16-main.service`
- nginx не установлен
- LLM/SD не в этом unit

## Рестарт

Только `./restart.sh` (чат + postgres если нужно). Не рестартить `.37`/`.52`.
