# Проверка 038

## Локальная

В изолированном окружении без `.env` запускать целевые `pytest` backend tests, `node --test tests/js/*.test.mjs`, `ruff check app tests`, `compileall app tests` и `git diff --check`. Python pytest требует проектные зависимости, включая SQLAlchemy.

## Живая

Нужен доступ к CT107. До выкладки создать rollback-архив в `/var/backups/web-chat/`, проверить свободное место и применить только 038. Перезапустить только `web-chat`, проверить read-only health и сценарии из `spec.md` в `[UX-TEST]`-беседах на 1440×900 и 390px. Обновить audit/backlog; не отмечать выпуск принятым до завершения сценариев.
