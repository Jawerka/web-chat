# Задачи 037

- [x] 037.1 Route matrix, admin-only зависимости, inactive-account gate и owner scope для gallery; regressions добавлены.
- [x] 037.2 `logs_append` не отправляется в system WS; logs API admin-only.
- [x] 037.3 URL allowlist, public-only media fetch, короткий timeout и без fetch при enrichment истории; regressions добавлены.
- [x] 037.4 MCP bearer/token scopes и owner-bound conversation access; общий SD semaphore в ToolExecutor.
- [ ] 037.4 Ограничить bind MCP интерфейсами LAN/WG и подтвердить сетевой контур на CT107.
- [x] 037.5 Retention удаляет только orphan attachments; production backup-data включает uploads по умолчанию.
- [ ] 037.5 Реализованы age encryption, копия AUTH_SECRET внутри архива и encrypted SQLite+uploads smoke-тест; Linux прогон, ключ/recipient на CT107 и серверная restore-репетиция остаются открыты.
- [x] 037.6 Same-origin redirect, обязательный login throttle, документация и изолированные regressions добавлены.
- [x] 037.6 Изолированный Python 3.12 suite: 764 passed, 5 skipped; route/security regressions входят в прогон.
- [ ] 037.7 Rollback-архив, контролируемый deployment, live smoke и запись приёмки.

## Проверка

Каждый поведенческий пункт получает изолированный pytest/JS тест. Полный Python suite пройден локально; среда — Windows Python 3.12, а production lock рассчитан на Linux. Приёмка не отмечается до проверки MCP bind на CT107, защищённого ключевого материала/restore rehearsal и контролируемой live-проверки с rollback-планом. Тесты и live-запросы не используют секреты в выводе.
