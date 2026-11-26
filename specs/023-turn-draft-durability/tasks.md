# Задачи

**Статус:** Реализация выполнена. Ручная приёмка F5/disconnect/two-tab и выпуск остаются открытыми.

- [x] T034: периодический reasoning draft с единственным flush-worker и безопасной финализацией.
- [x] T035: идемпотентный client_message_id, сохранение/восстановление отправки до ack.
- [x] T036: per-tab composer draft ID и изоляция pending attachments.
- [x] Выполнить проверки, оформить evidence и выпустить пакет.


## Исправление HTTP UUID — 2026-10-22

- [x] Совместимый UUID v4 через getRandomValues при отсутствии randomUUID.
- [x] Composer и Send используют общий генератор и один draft ID.
- [x] 6 Node regression tests passed: native/fallback, uniqueness, tabs, storage denial, Send.
- [x] Версионированы ссылки на три изменённых скрипта.
