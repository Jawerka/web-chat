# Контракты 015

- WS `/ws/events`, `/ws/{conversation_id}`: при auth_enabled отсутствующая,
  истёкшая, повреждённая сессия либо inactive user → close 1008 до accept.
  Чужая беседа → close 1008. Законный клиент получает прежний connected/pong.
- При auth_enabled legacy X-Web-Chat-User не заменяет сессию, даже с fallback flag.
- Адресный broadcast при effective_multi_user доставляется только совпавшему id;
  при auth_enabled None-подписчик не получает никакие системные события.
- PATCH/DELETE `/api/conversations/{conversation_id}/messages/{message_id}`, GET attachments: чужое/отсутствующее →404.
  Для доступного сообщения PATCH/DELETE во время active turn →409 с текстом «Уже выполняется генерация»;
  payload ошибки сверить с текущими клиентскими обработчиками.
- GET `/api/health/logs`: при auth_enabled нет сессии →401, действующий user →200.
  GET `/api/health` сохраняет публичность. `/api/logs` сохраняет существующую auth-защиту.
- auth_disabled/effective_multi_user=False: прежний public LAN UX и общие события.

Полный журнал требует сессию также с trusted loopback: прежнее исключение для
диагностики не подменяет FR-006. Остальные trusted endpoints не меняются.
