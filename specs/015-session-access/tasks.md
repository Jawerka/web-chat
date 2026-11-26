# Задачи 015-session-access

## Этап 1 — Подготовка
- [X] T001 Проверить закрытие 014 и baseline в docs/audit-progress.md.
- [X] T002 Утвердить существующую модель доступа в specs/015-session-access/research.md.

## Этап 2 — US1: подключения и события (roadmap T010)
Независимая проверка: оба WS проверяют сессию до accept; без auth UX прежний.
- [X] T003 [US1] Добавить матрицу сессий/владельцев в tests/test_ws_auth.py.
- [X] T004 [US1] Применить session-only и отказ до accept в app/services/request_user.py и app/api/websocket.py.
- [X] T005 [US1] Ограничить адресную рассылку в app/api/ws_manager.py и покрыть tests/test_ws_system_events.py.

## Этап 3 — US2: сообщения (roadmap T011)
Независимая проверка: три операции доступны только владельцу, busy не меняет данные.
- [X] T006 [US2] Добавить owner/busy-сценарии в tests/test_message_access.py.
- [X] T007 [US2] Проверить беседу перед операциями и busy в app/api/messages.py.

## Этап 4 — US3: журнал (roadmap T012)
Независимая проверка: journal требует cookie, public health остаётся.
- [X] T008 [US3] Добавить проверки anonymous/auth/no-auth в tests/test_health_logs_auth.py; обновить прежние ожидания loopback в tests/test_diag_logging.py и tests/test_trusted_internal.py.
- [X] T009 [US3] Применить текущую session dependency в app/api/health.py и отфильтровать анонимную рассылку журнала в app/api/ws_manager.py.

## Этап 5 — Общая приёмка
- [X] T010 Обновить docs/HANDBOOK.md, выполнить specs/015-session-access/quickstart.md и записать контрольную точку в docs/audit-progress.md.

## Зависимости и порядок
T001 → T002 → T003–T005 → T006–T007 → T008–T009 → T010.
US1 — минимальный законченный срез. US2/US3 проверяются независимо, выполняются
последовательно по roadmap. Параллельные примеры не применяются: общий manager/
session state и один активный исполнитель. Каждый срез включает свои тесты.
