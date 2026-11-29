# Выполнение аудита web-chat

## T001 — исходное состояние (2026-10-16)

- HEAD: `b594f264b599b7b00faa68e40fff19c115637613`.
- Сервисы: active, active, active.
- Health: `{"status": "degraded", "llm": "ok", "sd": "unavailable", "timeouts_ok": true}`.
- Активная фича: `{"feature_directory":"specs/014-regen-done-images"}`.
- Сверены SHA-256 всех 42 процитированных файлов аудита. Изменились: нет.
- Рабочее дерево было изменено до начала реализации; изменения сохраняются, не сбрасываются.

```text
M README.md
 M app/services/agent/__init__.py
 M app/services/agent/message_persister.py
 M app/services/agent/tool_call_handler.py
 M docs/AUDIT-BACKLOG.md
 M extensions/README.md
 M extensions/booru-web-chat/.gitignore
 M extensions/booru-web-chat/API.md
 M extensions/booru-web-chat/README.md
 M extensions/booru-web-chat/icons/icon.svg
 M extensions/booru-web-chat/icons/icon128.png
 M extensions/booru-web-chat/icons/icon16.png
 M extensions/booru-web-chat/icons/icon48.png
 M extensions/booru-web-chat/manifest.json
 M extensions/booru-web-chat/package-lock.json
 M extensions/booru-web-chat/package.json
 M extensions/booru-web-chat/scripts/generate-icons.js
 M extensions/booru-web-chat/src/background.js
 M extensions/booru-web-chat/src/extractors/derpibooru.js
 M extensions/booru-web-chat/src/extractors/e621.js
 M extensions/booru-web-chat/src/extractors/generic.js
 M extensions/booru-web-chat/src/extractors/images.js
 M extensions/booru-web-chat/src/extractors/index.js
 M extensions/booru-web-chat/src/extractors/reddit.js
 M extensions/booru-web-chat/src/extractors/rule34.js
 M extensions/booru-web-chat/src/format.js
 M extensions/booru-web-chat/src/inject.js
 M extensions/booru-web-chat/src/options.html
 M extensions/booru-web-chat/src/options.js
 M extensions/booru-web-chat/tests/extractors.test.js
 M extensions/sd-webui-character-aliases/README.md
 M extensions/sd-webui-character-aliases/data/.gitignore
 M extensions/sd-webui-character-aliases/javascript/character_aliases.js
 M extensions/sd-webui-character-aliases/scripts/character_aliases.py
 M extensions/sd-webui-character-aliases/style.css
 M extensions/sd-webui-web-chat-bridge/README.md
 M extensions/sd-webui-web-chat-bridge/javascript/web_chat_bridge.js
 M extensions/sd-webui-web-chat-bridge/preload.py
 M extensions/sd-webui-web-chat-bridge/scripts/web_chat_bridge.py
 M static/css/uploads-ref-lightbox.css
 M static/js/dom-utils.js
 M static/js/markdown.js
 M static/js/uploads-ref-lightbox.js
?? docs/AUDIT-2026-10-15.md
?? docs/AUDIT-IMPLEMENTATION-PLAN.md
?? extensions/booru-web-chat/refs/
?? extensions/booru-web-chat/rules.json
?? extensions/booru-web-chat/scripts/deploy-to-chrome.ps1
?? extensions/booru-web-chat/src/constants.js
?? extensions/booru-web-chat/src/extractors/civitai.js
?? tasks/
```

### Актуальность находок

- **F01**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F02**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F03**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F04**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F05**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F06**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F07**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F08**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F09**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F10**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F11**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F12**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F13**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F14**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F15**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F16**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F17**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F18**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F19**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.
- **F20**: процитированный код совпадает с аудитом; исходный вывод актуален для этого снимка.

Тесты и очистка на production не запускались. 014 имеет выполненные tasks; приёмка будет подтверждена в T009. Следующий пункт: T002.

## T002 — безопасный процесс тестов

- Копия: `/var/tmp/web-chat-audit-20261016`, без `.env`, данных, логов и Git; зависимости скопированы из текущего Python 3.12.3 venv, не переустанавливались в production.
- Запуск: `runuser -u nobody -- .venv/bin/python -m pytest ...`; доступ к `/root/web-chat/.env` проверенно запрещён правами ОС.
- `tests/bootstrap.py` вызывается до импорта app: временная SQLite, отказ от невременной БД и каталога с `.env`, отключение файлового журнала. Проверка URL в `tests/safety.py` разрешает только временную SQLite вне data проекта; URL с паролем не выводится при отказе.
- Проверка: `tests/test_bootstrap_safety.py tests/test_safety.py tests/test_db_url.py`: **15 passed**, 0.23s. Отдельно подтверждены отказ до импорта app, живые флаги очистки и отказ от `.env`.
- В production обновлены только тестовые файлы; runtime не изменён и restart не требуется.
- Baseline health: приложение degraded из-за SD unavailable, LLM ok; внешние сервисы не перезапускались.

## T003 и C01 — явные временные сессии

- Введена `isolated_session_factory`, создающая новую SQLite, seed-пресеты и закрывающая engine в finally. Три теста явно требуют fixture; захваченная фабрика в test_gallery_reencrypt удалена.
- Ingest-тест использует действующий seed preset_id, заголовок `[pytest]` и подменяет GENERATED_ROOT в модуле-потребителе; исходные проверки продукта сохранены.
- Объединённый прогон шести файлов: **20 passed**, 1.24s. Все три проблемных файла дополнительно прошли по одному и в обратном порядке.
- Запуск pytest --collect-only из рабочего каталога проверенно отклонён до импорта app: `.env` запрещён. Runtime и рабочие данные не менялись.
- C01: критерии T001–T003 подтверждены, соседние проверки safety/URL проходят. Выпуск runtime не выполнялся, дальнейшие изменения готовятся в отдельной копии.

Следующий пункт: T004 — проверить существующее резервирование.

## T004 — инвентаризация резервирования

```json
{
  "existing_local_archives": 0,
  "web_chat_timers": [
    "Sat 2026-10-17 00:00:42 MSK       16h Fri 2026-10-16 00:02:50 MSK       7h ago web-chat-cleanup.timer         web-chat-cleanup.service"
  ],
  "cron_paths": [],
  "root_crontab": "absent",
  "external_pve_nas": "not verified"
}
```

В локальных каталогах архивов не найдено. Единственный видимый web-chat timer — очистка; он не создаёт копии. Внешние PVE/NAS-копии не проверены, их отсутствие не утверждается.

## T005 — контрольная резервная копия

```json
{
  "archive": "/var/backups/web-chat/audit-20261016/web-chat-db-20261016T042003Z.tar.gz",
  "size_bytes": 987661751,
  "sha256": "9642f897277febc1083eafc26e1e7bff13e3be619cd0f89a908c84be2595b1fb",
  "manifest": {
    "app": "web-chat",
    "backup_version": 2,
    "backup_type": "full",
    "created_at_utc": "20261016T042003Z",
    "hostname": "web-chat",
    "root": "/root/web-chat",
    "archive_format": "tar.gz",
    "database_backend": "postgresql",
    "sqlite_files": [],
    "site_files": {
      "generated": true,
      "uploads": true
    },
    "postgres_dump": "data/postgres/web_chat.dump",
    "postgres_dump_format": "custom"
  },
  "secret_backup": "recovery-secret.json; root only, 0600; not in Git"
}
```

Создано штатным backup-all с флагами uploads/generated, без остановки сервиса. Архив полностью прочитан, manifest проверен. AUTH_SECRET сохранён отдельно только на сервере, права 0600 в каталоге 0700; копия на том же диске — контрольная перед изменениями, не защита от потери хоста. Внешнее резервирование остаётся неподтверждённым.

## T006 и C02 — проверенное восстановление

```json
{
  "restore_db": "web_chat_audit_restore_20261016",
  "restore_files": "/var/backups/web-chat/audit-20261016/restore-check",
  "counts": {
    "conversations": 10,
    "messages": 26,
    "media_assets": 368,
    "attachments": 26,
    "users": 2
  },
  "orphan_references": {
    "messages": 0,
    "attachment_assets": 0
  },
  "disk_documents_checked": 0,
  "missing_documents": 0,
  "decryption": "existing encrypted asset successfully decrypted",
  "production_stopped": false,
  "restored_db_access": "postgres only; default read-only"
}
```

Проверен SHA-256 архива; pg_restore выполнен с --exit-on-error исключительно в новую БД. Проверены история, ссылки, файлы документов и расшифровка существующего зашифрованного образца без вывода содержимого. Копия оставлена закрытой на сервере для восстановления; production не останавливался и не перезаписывался. Для удалённых PVE/NAS по-прежнему нет подтверждения.

## T007 — один источник зависимостей

- Канон — `pyproject.toml`; добавлены недостающие ddgs, bcrypt, itsdangerous. Alembic, PostgreSQL-драйверы и cryptography уже входят в канон и теперь устанавливаются также штатным установщиком.
- requirements.txt/dev — тонкие ссылки на editable project / dev extra. Явно ограничен setuptools discovery пакетом app.
- Установщик использует абсолютный путь к проекту и пропускает pytest в каталоге с `.env`: тестирование требует отдельной копии. Набор dev добавляет только pytest, pytest-asyncio, ruff.
- Python 3.12: установка с нуля в `/var/tmp/web-chat-install-20261016` прошла; импорт app.main, alembic, asyncpg, psycopg, cryptography, ddgs, bcrypt, itsdangerous успешен. bash -n установщика успешен.
- Изменена только упаковка/процедура установки; поведения работающего app и production venv это не меняет. Новый цикл SDD для поведения продукта не начинался, feature 014 остаётся активной.

## T008 — закреплённые версии и чистые установки

- Constraints содержит точные установленные версии текущего стенда, включая транзитивные зависимости. Ограничения сами по себе не добавляют пакеты. Production venv не изменён.
- Чистый dev-venv `/var/tmp/web-chat-locked-20261016`: установка, pip check, импорт/миграции/seed/HTTP на временной SQLite — успешно.
- Новая PostgreSQL `web_chat_audit_smoke_20261016`: Alembic upgrade head, seed и HTTP — успешно. База отдельная, CONNECT для PUBLIC отозван.
- Повторный чистый production-venv `/var/tmp/web-chat-locked-repeat-20261016`: все общие версии совпадают с dev-venv, pytest/pytest-asyncio/ruff не установлены; SQLite smoke успешен.
- Установщик применяет constraints; в DEPLOY.md описаны ограничения платформы и безопасный запуск. Smoke не делает вызовов моделей и не заменяет UI-приёмку T009.

## T009 и C03 — приёмка 014 и baseline

- UI-приёмка Send, Regenerate, Edit+Send, img2img, повтор после F5 выполнена в браузере на :18090; реальные LLM/SD заменены локальными заглушками. Новые изображения видны до F5 и сохранены после него. Дублирующих запусков нет. Подробности добавлены в quickstart 014; runtime не менялся.
- Целевые автотесты 014/013: **9 passed**.
- Полный baseline: **607 passed, 7 failed, 6 deselected, 42.42s**. Запуск от nobody в отдельном network namespace, loopback поднят, маршрута к production-моделям нет; pytest-timeout 2.4.0 установлен только в диагностический venv, 25s на тест. Ограничение не сработало ни разу.
- Первый прогон без сетевой изоляции прерван после длительного ожидания; его числа не используются как результат baseline. Следующие общие прогоны должны сохранять сетевую изоляцию.
- После T003 три прежних падения устранены. Оставшиеся семь не выданы за семь новых production-ошибок:
  - Alembic-on-SQLite: constraint ALTER в PostgreSQL-ориентированной ревизии; штатный SQLite create_all/migrate и отдельный PostgreSQL smoke проходят. Уточнить тест в T044.
  - hidden_turn_cancel: устаревшее сравнение сигнатуры JS после 014, T044.
  - llm_context_vision_lazy: подтверждённое чтение BLOB мимо кэша, F16/T037.
  - health_public_base_url: устаревший адрес и ожидания конфигурации, T038–T039/T044.
  - nested_generate/shared semaphore: проверить мок/межтестовое состояние и модель слотов, T028–T030/T044; отдельный production-дефект одним падением не доказан.
  - media_llm_denied_without_trust: ожидание 401 против 404 с текущими настройками, T044.
  - commit_or_settle log: состояние/ожидание журналирования, T044.

```text
FAILED tests/test_alembic_migrations.py::test_alembic_upgrade_creates_tables - NotImplementedError: No support for ALTER of constraints in SQLite dialect. Please refer to the batch mode feature which allows for SQLite migrations using a copy-and-move strategy.
FAILED tests/test_hidden_turn_cancel.py::test_start_streaming_bumps_epoch_and_awaits_ack - AssertionError: missing start marker: function startStreaming(app) {
FAILED tests/test_llm_context_vision_lazy.py::test_get_llm_bytes_uses_cached_llm_data_without_get_by_id - AssertionError: get_by_id must not load full BLOB
FAILED tests/test_regression_checklist.py::test_health_public_base_url_follows_request_host - AssertionError: assert 'http://localhost:8090' == 'http://192.168.88.44:8090'
FAILED tests/test_subagent_runner.py::test_nested_generate_waits_on_shared_sd_semaphore - assert False
FAILED tests/test_trusted_internal.py::test_media_llm_denied_without_trust - assert 404 == 401
FAILED tests/test_turn_recovery.py::test_commit_or_settle_survives_broken_db_commit - assert False
```

C03: упаковка и зависимости проверены, приёмка активной 014 подтверждена. Следующий пункт — T010; новая продуктовая фича проходит SDD до изменения app. Не коммитить без запроса.

## T010 — доступ к WebSocket и событиям

- SDD 015-session-access создан после приёмки 014; spec-quality 16/16, constitution PASS, hooks отсутствуют. Веток/коммитов нет.
- До исправления 15 новых проверок воспроизвели обход сессий/рассылки. После исправления матрица missing/invalid/expired/inactive/unknown/header, владелец, чужая беседа, auth-disabled и legacy-header, маршрутизация событий: **38 passed**, 7.88s вместе с соседними WS/auth tests.
- Добавлен единый require_websocket_user до accept; auth_enabled не позволяет заменить cookie legacy-заголовком, как и HTTP. Системный канал и чат используют одну проверку. При effective_multi_user адресный payload не получает None; при auth_enabled None не получает и журнал.
- Уточнение roadmap по фактическому коду: в одиночном режиме без auth/изоляции legacy-галерея помечает события owner id, но получатель публичный; общая доставка сохраняется, чтобы не сломать обновление галереи.
- Изменения app пока только в отдельной копии; выпуск production после T012 и общей приёмки 015. Следующий пункт T011.

## T011 — права на сообщения и busy

- До исправления: 5 failed / 7 passed новых проверок; подтверждены чужой GET attachments/PATCH/DELETE и отсутствие busy-защиты.
- Общий helper проверяет доступную беседу раньше чтения сообщения; три маршрута используют get_request_user. PATCH/DELETE после owner-проверки дают прежний для REST текст «Уже выполняется генерация», HTTP 409. Вложения владельца читаются и во время хода.
- Проверки подтверждают отсутствие изменений после отказа, одинаковый 404 для чужого/несуществующего и работоспособность владельца.
- Прогон test_message_access, test_message_actions, test_multi_user, test_ws_auth: 38 passed in 4.96s. Изменения app пока только в отдельной копии. Следующий пункт T012.

## T012, C04 и выпуск 015

- Прямой доступ к /api/health/logs теперь требует действующую сессию при auth_enabled, включая trusted loopback. Публичный health и LAN-режим без auth сохранены. Два старых теста, ожидавших публичный журнал, обновлены по FR-006; сессионная матрица независимо проверяет и разрешённый доступ.
- Целевой пакет 76 passed; loopback+матрица 8 passed; после форматирования 36 passed. Полный network-isolated suite **647 passed / 7 failed / 6 deselected**, 47.34s, новых падений относительно T009 нет.
- UI после обновления процесса тестового стенда: Send, Regenerate, Edit+Send, F5 — успешно; подтверждение web-chat-acceptance-015.png сохранено локально среди outputs. Реальные модели для приёмки не использовались.
- Выпуск на рабочий сервер подтверждён: {"status": "degraded", "llm": "ok", "sd": "unavailable", "active_generations": 0}; app/database/MCP/LLM ok. Внешний SD остаётся unavailable, как до работы.
- Свежая копия: `/var/backups/web-chat/audit-20261016/pre-015/`; manifest, SHA, исходные runtime-файлы и прежние логи сохранены. Перед записью SHA исходных app-файлов проверены; посторонние прежние изменения не затронуты. Выполнен штатный restart только web-chat.
- Фича 015 закрыта по tasks/quickstart, C04 пройдена. Следующий пункт T013: сохранность исходника SD при сбое commit.

## T013 — исходники после внешнего commit

- SDD 016-durable-turn-results: quality 16/16, constitution PASS, source-before фиксирует актуальные файлы, включая прежние незакоммиченные изменения persister.
- До исправления все 16 новых сценариев воспроизводили раннее удаление. После: 20 passed вместе с registry/ingest.
- SQLAlchemy Session хранит очередь удаления с версией файла. Только outer commit удаляет прочитанный исходник и неизменённые миниатюры; rollback/close/SAVEPOINT сбрасывают соответствующие записи. Замена файла сохраняется, ошибка unlink не превращает durable commit в ошибку.
- Оба пути ingest подключены; runtime пока staging, пакет выпускается после T015. Следующий пункт T014.

## T014 — commit перед ack/done

- В изолированном красном прогоне 6/6 новых тестов подтвердили преждевременный ack/done. Прогон без network namespace сначала ожидал SD-discovery; его таймауты не считаются дефектами durability. Все дальнейшие orchestrator-проверки выполняются без сети к моделям.
- ack перенесён после commit подготовки Send/Regenerate. Единый emit_turn_done сначала фиксирует финальный/частичный ответ, затем отправляет done и запускает title в отдельной сессии. Убраны commits после done в normal/regen/overflow/anti-loop.
- Независимый читатель во время ack/done видит запись; regen ack видит зафиксированное удаление старого ответа. Ошибка commit не отправляет done и не запускает title. Отдельно проверен anti-loop без лишнего post-done commit.
- 24 passed: новая матрица и соседние orchestrator, title, tool-limit, anti-loop, 014. Старые моки двух title-тестов получили async commit, функциональные ожидания не ослаблены.
- T014 уложился в 5 файлов; исходный SHA handler добавлен до правки, его прежние изменения сохранены. Runtime пока staging. Следующий пункт T015.

### Временные материалы проверок

После успешной приёмки удалены только созданные этой работой лишние install-venv и распакованный dump (архив и восстановленная закрытая БД сохранены): `/var/backups/web-chat/audit-20261016/restore-check/data/postgres/web_chat.dump`, `/var/tmp/web-chat-install-20261016`, `/var/tmp/web-chat-locked-repeat-20261016`. Тестовая копия и основной locked-venv сохранены.

## T015, C05 и выпуск 016

- Матрица SQLite: **29 passed**, 3.15s. Для user/final/overflow commit проверены Send и Regenerate: нет ложного ack/done; отдельно сохранённая картинка переживает откат ответа.
- PostgreSQL smoke на новой закрытой `web_chat_audit_smoke_016`: 5 сценариев прошли, включая реальное чтение из второй сессии во время ack/done. Рабочая/восстановленная БД не использовались.
- Полный network-isolated suite: **676 passed / 7 failed / 6 deselected**, 50.50s; новых падений нет. Статические проверки новых/изменённых файлов прошли.
- UI с новым runtime: Send, Regenerate, Edit+Send, картинки до/после F5 — успешно; скриншот `web-chat-acceptance-016.png` сохранён локально в outputs.
- Выпуск подтверждён: {"status": "degraded", "llm": "ok", "sd": "unavailable", "active_generations": 0}; app/database/MCP/LLM ok. Внешний SD не рестартился и остаётся unavailable как прежде.
- Копия и исходные файлы: `/var/backups/web-chat/audit-20261016/pre-016/`; до записи сверены source-before SHA, включая уже изменённые persister/handler. Эти пользовательские изменения не сбрасывались.
- 016 закрыта по tasks/quickstart, C05 пройдена. Следующий пункт T016: живучесть обработчиков очереди после отмены.

## T016 — живучесть очереди

- SDD 017-heavy-queue-lifecycle: quality 16/16, constitution PASS.
- До исправления: 5 failed / 1 passed новых сценариев. После: **9 passed** с прежними тестами очереди.
- Проверены cancel/timeout queued и running с cancel_event, отменённая queued job без event и ошибка уже не ожидаемой функции. Во всех случаях следующий запрос выполняется; лишний побочный эффект не запускается.
- Любой set_result/set_exception защищён от done/cancelled Future; queued done Future пропускается до fn. Runtime пока staging. Следующий пункт T017.

## T017 — ограниченное завершение очереди

- До исправления 6 failed / 1 passed новых сценариев: running без queued обходил drain, gather мог ждать бесконечно, повторный запуск использовал закрытый executor.
- После: **18 passed** вместе с liveness, обычной очередью, shutdown и ToolExecutor. stop(0)/stop(0.05) завершаются в срок + <0.25s; клиенты получают JobCancelled. Обычный drain возвращает результат.
- После остановки run_sync отклоняется до явного start. Новый executor/asyncio.Queue создаются только когда прежние thread Futures действительно завершились; новый пул не обходит старую ещё работающую функцию.
- Поток физически не уничтожается: это ограничение Python. Остановка ожиданий bounded, окончательным завершением зависшего процесса при необходимости управляет systemd. Тестовые блокировки освобождаются в finally. Runtime пока staging; следующий пункт T018.


## Результат приёмки 2026-10-16 — выполнена

- T016: 6 новых сценариев отмены queued/running и исключения fn; вместе с прежними — 9 passed.
- T017: 7 новых сценариев deadline/drain/restart; совместно — 18 passed.
- T018: 6 новых health-сценариев; целевые проверки — 29 passed.
- Полный suite в network namespace: 695 passed, 7 failed, 6 deselected, 51.54s.
  Новых падений и setup/teardown errors нет; семь прежних сбоев совпадают с 016.
  Тестовая очередь изолирована на тест и завершается до закрытия его event loop.
- UI: Send/Regenerate/Edit+Send/F5 на синтетическом стенде проверены;
  /health показывает обработчиков 2/2, занятые/ожидающие задачи и возраст очереди.
- Свежий backup, source SHA, узкий выпуск и штатный restart выполнены.
  app/database/MCP/LLM ok, внешний SD unavailable как до выпуска.
- Уже исполняющийся Python-поток принудительно не уничтожается. До его завершения
  повторный start очереди отклоняется, чтобы не обходить предел параллельности.

Следующий roadmap-пункт T019: отмена молчащего LLM stream.

Контрольная копия/исходники/проверка выпуска: `/var/backups/web-chat/audit-20261016/pre-017/`. Выполнено 18/54, C06 закрыта.


## T019 — отмена молчащего LLM

8 новых тестов до исправления воспроизвели зависание resolve/create/read и отсутствие
close при завершении/ошибке callback/Task.cancel. После исправления вместе с reasoning
проверками: **12 passed**. Соревнуются сами сетевые await со сигналом, проигравшая
задача отменяется и собирается. Созданный ответ закрывается, включая гонку создания
и внешней отмены. Частичные text/reasoning/tool calls сохранены. Пока только staging;
выпуск после T020–T021 и общей приёмки 018. Схема БД и внешние модели не затронуты.


## T020 — запрос принадлежит субагенту

До исправления 2 новых сценария timeout/Task.cancel оставляли активный LLM-запрос;
пользовательская отмена и normal/error уже работали. После общего finally cancel +
gather для обеих задач: **17 passed** с T019/reasoning. Незавершённых mock-запросов
и ожиданий сигнала после выхода нет. Только staging, общий выпуск 018 впереди.


## T021 — владение разрешением дерева

До исправления Task.cancel и release/cancel теряли permit: 2 failed / 5 passed.
Cleanup теперь всегда завершает acquire/таймер/сигнал; permit передаётся caller
только после cleanup, в остальных выходах возвращается ровно один раз.
Целевые slot/depth/LLM проверки прошли. Приёмка и выпуск 018 ещё впереди.


## Результат приёмки 2026-10-16 — выполнена

- T019: сначала 8 failed; после исправления 12 passed вместе с reasoning.
  Дополнительно проверены отмена одновременно с созданием ответа и настоящий
  OpenAI SDK/httpx SSE-транспорт без сети: HTTP response закрывается.
- T020: до исправления timeout и Task.cancel оставляли запрос (2 failed / 3 passed);
  после cleanup обеих дочерних задач — 17 passed с T019/reasoning.
- T021: до исправления Task.cancel/release-cancel теряли permit (2 failed / 5 passed);
  после cleanup точная ёмкость сохранена. Итоговые целевые проверки — 32 passed, 1.30s.
- Полный network-isolated suite: 715 passed, 7 failed, 6 deselected, 46.38s.
  Семь прежних падений совпадают с 017; новых падений и setup/teardown errors нет.
  Три дополнительные транспортные проверки выполнены после full без изменений runtime.
- Перед выпуском дождались отсутствия активной генерации. Создан свежий backup,
  сверены исходные SHA, выполнен узкий выпуск и штатный restart web-chat.
  Состояние сервисов после выпуска записано ниже; внешние модели не перезапускались.
- Частичные text/reasoning/tool calls сохраняются; внешняя Task.cancel пробрасывается
  после очистки. Закрытие транспорта не гарантирует остановку вычислений на удалённой модели.
- БД не менялась, внешние модели не перезапускались, коммитов нет.

Следующий roadmap-пункт T022: выбранная модель по всей цепочке делегации.

Состояние после выпуска: {"app": "ok", "llm": "ok", "sd": "ok", "database": "ok", "mcp": "ok", "wd_tagger": "ok"}.

Копия/исходники/проверка выпуска: `/var/backups/web-chat/audit-20261016/pre-018/`. Выполнено 21/54; C07 закрыта.




## T022 — выбранная модель по цепочке делегации



Сквозной тест Send/Regenerate → general → document сначала: 2 failed / 2 passed;

штатный None уже работал, явный выбор терялся у потомков. Модель теперь проходит

orchestrator → ToolExecutor → spawn handler → runner → worker executor.

Проверены пять LLM-вызовов на дерево, два persisted run глубин 1/2 и неизменные

LLM/SD overrides. Вместе с integration overrides/depth целевые проверки прошли.

Пока staging; выпуск после T023–T024 и общей приёмки 019.



## T023 — разрешения инструментов на сервере

6 новых сценариев до изменения были красными. Теперь явный набор пресета/роли
проверяется в executor и до ожидания SD semaphore у coordinator/worker. Document
и ограниченный coordinator отклоняют generate_image с tool_not_allowed даже
при занятом SD, следующий extract_text проходит. None сохраняет standalone-
совместимость, пустой набор запрещает всё. Матрица исходного пресета проходит
через general к image-специалисту. Targeted policy/model/preset/depth: **27 passed**.
Только staging до приёмки 019. T024a уточнён до 5 файлов: общий формат отказа
добавляется в ToolExecutor до использования coordinator/worker.


## T024a/b — object/schema контракт и восстановление хода

T024a до исправления: 17 failed / 1 passed; после строгого JSON-object parse и
структурированного tool-result coordinator/worker продолжают тот же ход и исполняют
последующий валидный вызов. T024b до исправления: 9 failed / 4 passed; прямой executor
теперь проверяет тип до .keys, schema не подменяет null/[] пустым объектом, ошибки
схемы имеют тот же invalid_tool_arguments. Пустой объект для get_gallery допустим.
Целевые input/policy/model/preset проверки прошли. Выпуск после общей приёмки 019.


## Уборка проверочной копии восстановления

После успешной приёмки восстановления T006 удалена только созданная нами закрытая
временная БД `web_chat_audit_restore_20261016` (~0.85 GiB). До удаления проверены
отсутствие подключений, владелец postgres, сохранённый restore-verification.json и
повторный SHA исходного контрольного архива. Все архивы и recovery secret сохранены.
Это освободило место для следующего свежего checkpoint без удаления копий истории.

Первый full 019: 755 passed / 11 failed / 6 deselected. Четыре новых падения —
старая fault matrix пыталась generate_image в default (запрещено набором пресета).
В отдельном приёмочном срезе T010 setup переведён на настоящий image_gen; все
исходные проверки commit/rollback/независимого сохранения картинки сохранены.


## Приёмка и выпуск 019 — 2026-10-21

Возобновлена последняя начатая фича 019; до выпуска runtime оставался на 018.
Исходные SHA всех восьми файлов source-before совпали с рабочей установкой.
Отличия проверочной копии ограничены семью runtime-файлами, четырьмя новыми
тестовыми файлами и setup test_persistence_fault_matrix.py.

- Целевые model/policy/input/persistence/overrides/preset/depth: **66 passed**, 3.91s.
- Полный suite: **759 passed, 7 failed, 6 deselected**, 56.74s; состав семи
  падений точно совпадает с baseline 018. Новых падений нет. Запуск в отдельной
  копии от nobody, в network namespace, без доступа к production БД/LLM/SD.
- Ruff: 140 прежних замечаний; сравнение нормализованных file/code/message
  подтвердило отсутствие новых. Общий lint и полный suite не объявляются зелёными.
- Свежий полный архив БД/uploads/generated проверен чтением tar и SHA-256.
  Исходники для отката и manifest сохранены, Python исходники отката компилируются.
  Копия: /var/backups/web-chat/pre-019-20261021/. Проверка восстановления БД
  остаётся ранее выполненной T006; новый архив проверен без восстановления поверх prod.
- Перед выпуском active_generations/pending/busy_workers = 0. Перенесены только
  проверенные 7 runtime и 5 test файлов; исходные пользовательские правки сохранены.
  После ./restart.sh: app/LLM/SD/database/MCP/wd_tagger = ok, workers = 2/2;
  главная страница и /health отвечают 200, все три systemd units active.
- Сверены SHA выпущенных файлов с проверочной копией. Обновлён HANDBOOK.
  БД не менялась; LLM/SD не перезапускались; коммитов нет.
- Предварительная очистка UI-журнала в restart.sh выдала предупреждение,
  сам перезапуск и последующая проверка health завершились успешно.

T024 и C08 закрыты. Выполнено 24/54 roadmap-задачи; фичи 015–019 выпущены.
T025–T054 ещё не реализованы в рамках этого возобновления; следующий пакет
T025–T027 (источники вложенных специалистов) требует новой спецификации.


## T025–T027 — доказательства вложенных специалистов (feature 020, 2026-10-22)

- SDD 020 создан: требования/quality checklist, plan, research, data model, tasks и quickstart. Constitution check PASS; MCP/DB schema не расширялись.
- T025/T026 реализованы: child folds передают quotes, artifacts и structured citations; artifacts дедуплицируются по типу/ресурсу, заголовки и provenance объединяются; citations связываются через source_id с URL или attachment_id и известным fragment. Старый quotes-only формат сохранён.
- T027 реализован в коде: coordinator собирает web sources с нескольких веток, игнорирует локальные номера и назначает общий порядок; rejected/error/partial вложенная работа помечается completeness=partial с причиной. Существующий UI читает сохранённый content_json.web_sources; восстановительный тест прошёл.
- Проверка в секрето-свободной `/var/tmp/web-chat-020-run`, от nobody, с временной SQLite и network namespace: `ruff check` изменённых Python файлов — clean; шесть целевых файловых срезов — **47 passed, 3.19s**. Отдельно nested source reconciliation — **6 passed**.
- Финальная проверка: **48 passed, 3.22s**, Ruff clean. UI contract подтверждён существующим renderer по `content_json.web_sources` и `test_subagent_ui_persist.py`; реальные модели не вызывались. Снимок отката к состоянию до 020: `/var/backups/web-chat/pre-020-20261022/code/`. Полный архив PostgreSQL/uploads/generated: `/var/backups/web-chat/pre-020-20261022/db/web-chat-db-20261021T215447Z.tar.gz`, размер 1,027,469,114 bytes, SHA-256 `128d372a979ad426b08f458f179067bcbba61f3e606cac16a984b7f1f3da0973`; manifest подтверждён. `./restart.sh` перезапустил только web-chat; app/LLM/SD/database/MCP/wd_tagger=ok, active_generations=0, workers 2/2, pending=0. C09 закрыта. Внешние SD/LLM не перезапускались. Коммитов нет.


## T028–T030 — планирование дерева субагентов (feature 021, 2026-10-22)

- SDD 021: раздельный учёт live nodes / compute permits, общий бюджет дерева, частичные результаты, cancel-safe handoff; defaults: 6 живых run, 8 запусков, 40 tool calls, 180 секунд, 2 compute permits, SD=1. Новых миграций и сервисов нет.
- Родительский `ComputeLease` освобождается на ожидании child и возобновляется после него; отменённый/deadline-cancelled родитель не reacquire-ит permit. Runner сохраняет цитаты, citations и артефакты в partial fold по timeout. Tree run/tool/deadline причины точные и входят в неполный результат.
- Regression: две реальные цепочки general→specialist проходят при двух permits; ошибка одной дочерней ветки не блокирует соседнюю; live counter возвращается в 0. Cancel/permit utility и отдельные run/live/tool/deadline ограничения проверены. SD binary semaphore тест отдельно подтверждён.
- Изолированная копия `/var/tmp/web-chat-021-run`, без `.env`, nobody, временная SQLite, network namespace. Ruff: clean. Targeted tests: **36 passed, 3.50s**; SD serialization: **1 passed, 0.19s**.
- Pre-021 runtime rollback snapshot `/var/backups/web-chat/pre-021-20261022/code/`, manifest SHA-256 проверен. Полный архив `/var/backups/web-chat/database/web-chat-db-20261021T221048Z.tar.gz` (1,027,469,191 bytes), SHA-256 `ee18bd3237a1c2065e32620680636d29a88ed24908039194233dfb11473ad6b2`; `manifest.json`, PostgreSQL dump, uploads и generated listing проверены.
- Выпуск через `./restart.sh`: web-chat и cleanup timer active; app/LLM/SD health ok; active_generations=0; workers 2/2, busy=0, pending=0. LLM/SD не перезапускались; коммитов нет. C10 закрыта.


## T031–T033 — восстановление subagent runs (feature 022, 2026-10-22)

- `source_user_message_id` подтверждён как существующий turn identity; добавлен nullable UUID `process_instance_id` и index. PostgreSQL migration `aa22bb33cc44`, SQLite idempotent migrate.
- Создан `turn_recovery` startup pass после `init_db` и до очереди: старые/null process queued/running становятся `failed/process_restarted`; повтор не меняет terminal rows, результат/trace/evidence сохраняются как partial. Новые LLM/SD/tools не повторяются. Существующая `settle_interrupted_turn` сохранена.
- WS ack регистрирует active user turn в manager; завершение task очищает его. `generation-status`/`connected` фильтрует live snapshots по active turn и текущему process; draft cache не оживляет stale status, terminal history остаётся привязанной к исходному сообщению.
- Изолированный no-env copy, nobody, SQLite/network namespace: Ruff clean; 26 recovery/UI/WS tests passed; combined related slice **50 passed**, одна aiosqlite event-loop teardown warning в `test_websocket_cancel_mid_turn`, без test failures. SQLite legacy migration idempotent.
- Disposable PostgreSQL: `alembic upgrade head` на пустой DB; upgrade из b0 с искусственной terminal row сохранил её `succeeded`/payload, новая колонка nullable UUID и index подтверждены. Обе disposable DB удалены.
- Полный backup: `/var/backups/web-chat/database/web-chat-db-20261021T222345Z.tar.gz` (1,027,469,214 bytes), SHA-256 `21fbca6d8f92f1b8ee382366ca7e5d18ee0502079bc30d784eb9905679fe61d9`; manifest и tar paths проверены. Rollback source `/var/backups/web-chat/pre-022-20261022/code/`, SHA manifest clean; schema migration additive.
- После `./restart.sh`: Alembic current `aa22bb33cc44`; process_instance_id column exists; no queued/running rows remained. Health app/LLM/SD=ok; active_generations=0; workers 2/2; busy/pending=0. Внешние LLM/SD не перезапускались; коммитов нет. C11 закрыта.


## T034–T036 / пакет 023 — сохранность reasoning, send и attachments (2026-10-22)

- Зафиксирована SDD: `specs/023-turn-draft-durability/`.
- Реализовано: единый periodic flush-worker сохраняет текст и reasoning; крупные чанки продолжают сбрасываться немедленно; final flush отменяет/ожидает worker перед завершением.
- Реализовано: `client_message_id` с уникальностью на беседу, ранний повторный ACK без запуска второго turn, durable retry envelope в `sessionStorage`, восстановление composer при локальной ошибке и повтор после reconnect.
- Реализовано: `attachments.draft_id`, upload/link/delete scoped по владельцу; detail API получает tab draft ID, не выдавая pending из соседней вкладки. Старые клиенты остаются совместимыми с NULL-владельцем.
- Проверки в `/var/tmp/web-chat-023-run`, от `nobody`, с временной SQLite и network namespace: Ruff clean; Node syntax clean; целевые тесты **28 passed**. Добавлены regressions на reasoning persistence/final flush task, старую SQLite migration, duplicate WebSocket ACK, attachment claim/cleanup и detail API scope.
- Общее `test_alembic_upgrade_creates_tables` падает в старой ревизии `c1d2e3f4a5b6` (SQLite не поддерживает её `ALTER CONSTRAINT`); новая миграция не достигается. Этот известный baseline failure ранее записан в T009.
- Осталась ручная browser-приёмка трёх сценариев; C12 не закрыта. Изменения не коммичены и сервис не перезапущен.
- Предпусковой health: app, LLM, PostgreSQL, MCP, WD14 ok; SD `.52` unavailable (baseline T002); active turns 0.
- Релиз заблокирован резервированием: свободно 806 МБ, предыдущий полный архив 1,027,469,214 байт; temp staging требует дополнительное место. Требуется освободить место или предоставить серверный backup mount.

## T037–T039 / пакет 024 — медиа, адреса интеграций и модель LLM (2026-10-22)

- Реализовано: cache hit llm_data проверяется после ACL metadata и без чтения source BLOB; повреждённый cache очищается и восстанавливается из оригинала.
- Реализовано: пример конфигурации и defaults Booru/character aliases приведены к .38 и .37; сохранённые пользовательские overrides остаются приоритетными.
- Реализовано: API возвращает model_matches; UI предупреждает о несовпадении каталога, не подменяя выбранное имя и объясняя, что alias может поддерживаться отдельно.
- Изолированные проверки: Ruff clean; изменённый JS прошёл
ode --check; media/config/health **18 passed**; пакет 023 streaming/attachments **19 passed**; Booru defaults **2 passed**.
- Общий набор с WebSocket/оркестратором не завершился в выделенное время при объединённом запуске; пакет 023 ранее имел отдельный успешный прогон 28 тестов (см. раздел выше). Реальные LLM/SD не вызывались.
- C12 ручная browser-приёмка ещё открыта; поэтому C13 и задачи T037–T039 остаются формально незакрытыми в счётчике. Изменения перенесены в рабочее дерево, но не перезапущены и не выпущены.
- Резервная копия/выпуск остаются заблокированы свободным местом на сервере; внешний SD .52 на baseline был недоступен и не затрагивался.

## T037–T044 — media, SD/MCP lifecycle, context/test stability (2026-10-22)

- T037–T039 реализованы и проверены: cache hit не читает source BLOB после ACL; текущие `.38/.37` defaults не затирают overrides; mismatch model отображается без подмены. Targeted media/config/health tests: 18 passed; Booru defaults: 2 passed; Ruff/JS syntax clean.
- T040: generation ReadTimeout и общий ambiguous ConnectionError не повторяют POST, возвращают явный outcome-unknown; ConnectTimeout сохраняет bounded retry. `test_sd_http.py` + `test_img2img_batch.py`: 8 passed.
- T041–T042: MCP document/subagent/network handlers используют FastAPI event loop через cancellation-aware bridge; SD MCP dispatch идёт через ToolExecutor/shared heavy queue; self-HTTP отсутствует. Dedicated PostgreSQL migration acceptance: 1 passed; document/subagent acceptance при активной chat session и mocked SD interrupt: 1 passed. Test database `web_chat_mcp_test_20261022` удалена.
- T043: подтверждён и удалён неиспользуемый `prepare_regenerate_turn_messages`; рабочие normal/regenerate paths и existing multimodal fixtures сохранены.
- T044: JS `startStreaming` теперь проверяется runtime Node harness; obsolete Host/security assertions приведены к текущему контракту; tests явно задают активный subagent turn; test fixture перевязывает event-loop-bound SD semaphore и очищает log flush task. Закрытый loop не создаёт сиротский coroutine.
- Та же context/async-sensitive выборка прошла в прямом и обратном порядке: 14 passed, 1 skip в каждом запуске. Полный изолированный suite без live/load: **802 passed, 1 skipped, 7 deselected**, без новых warnings; сеть отключена, production DB/LLM/SD не использовались.
- Прежние семь baseline failures классифицированы: cache/semaphore/Host/security ожидания теперь проходят после исправления кода/тестов; SQLite-only Alembic case заменён безопасным opt-in Postgres test (actual migration passed); `test_commit_or_settle_survives_broken_db_commit` больше отсутствует в текущем test tree.
- Изменения пакетов 025–027 перенесены из staging в рабочее дерево; сервис не перезапускался, внешние LLM/SD не затрагивались, коммитов нет.
- Release всё ещё pending: C12 browser acceptance не выполнена; свободного места на сервере недостаточно для полного backup (~793 МБ против архива ~1.03 ГБ). Поэтому C13/C14/C15 остаются открытыми по backup/release критерию.

## Предрелизная подготовка T045 (2026-10-22)

- По выбору пользователя освобождено место: удалены только временные копии/тестовые venv в `/var/tmp` и восстанавливаемые пакетные кэши; существующие резервные архивы в `/var/backups/web-chat` сохранены.
- Полный backup до выпуска создан: `data/backups/database/web-chat-db-20261022T035727Z.tar.gz`, тип `full`, включает PostgreSQL custom dump, `data/generated` и `data/uploads`. SHA-256: `e500ea4ec51e4602ed296bf40f8dafa1e6c6ad6eb1cded06fc892b90c0260a5f`. Архив перечислен tar, manifest подтверждает обе директории; извлечённый во временный каталог dump успешно прочитан `pg_restore --list` (87 строк объектов). База не восстанавливалась и не изменялась.
- Снимок исходников перед выпуском: `/var/backups/web-chat/pre-027-20261022/code/working-tree.tar.gz`; SHA-256: `74176609cf647fafee3e3975b5494a85020c99298ad257eab9688f8b5d02a45d`. Созданы manifest и rollback instructions; архив gzip проверен, `.env` и runtime data не включены.
- После создания backup свободно около 1.7 ГБ. `web-chat.service` оставлен без перезапуска; исходные LLM/SD не вызывались. Промежуточная health-проверка показывала SD `.52` unavailable; последняя read-only проверка перед выпуском вернула `health=ok`, `llm=ok`, `sd=ok`.
- C12 остаётся открытой: доступный браузерный стенд показывает только страницу входа; отдельной тестовой аутентифицированной сессии/стенда с mock LLM и SD нет. Рабочие чаты, реальные LLM и SD для проверки не использовались. Требуются F5/disconnect/two-tab проверки package 023 в изолированном UI.
- Поэтому T045, C12–C15 release gates и production restart остаются незакрытыми. Код не коммичен.


## T045 — итоговая приёмка и контролируемый выпуск (2026-10-22)

- C12 пройдена на /var/tmp/web-chat-c12-stage: отдельная копия исходников и PostgreSQL, временный пользователь, LLM mock на loopback 18092, SD mock на loopback 18093, UI через временный SSH tunnel. Рабочие чаты, .env, LLM .37 и SD .52 не использовались.
- Browser acceptance пакета 023: после WS handshake failure текст остался в composer и восстановился после загрузки страницы; успешная отправка с медленным mock stream пережила F5; сохранённый reasoning отобразился после F5 и раскрылся с исходным текстом; две вкладки одновременно держали разные pending-файлы c12-red.png и c12-blue.png без перетекания.
- Изолированная полная проверка до выпуска: 802 passed, 1 skipped, 7 deselected, Ruff clean; PostgreSQL Alembic acceptance прошла на отдельной тестовой БД. Обычная и обратная последовательность async/context-sensitive выборки: 14 passed, 1 skip каждая.
- Путь chat → image → img2img → F5 ранее принят на синтетических SD-результатах по quickstart 014 (запись 2026-10-16); сохранение, отмена, вложенные субагенты и lifecycle MCP покрыты целевыми проверками пакетов 018–027 и полным изолированным набором. Качество генерации на реальном SD и реальные сетевые ошибки не провоцировались.
| Finding | Disposition | Evidence |
|---|---|---|
| F01 | Исправлено и проверено | T010/T012: WebSocket authentication/session contract; included in isolated suite. |
| F02 | Исправлено и проверено | T011: message edit/delete ownership checks. |
| F03 | Исправлено и проверено | T012–T014: generated image preservation across DB commit/rollback; T006 restore verification. |
| F04 | Исправлено и проверено | T015–T017: queue workers survive timeout/cancel and release capacity. |
| F05 | Исправлено и проверено | T019–T021: cancellation closes child LLM requests and returns tree permits. |
| F06 | Исправлено и проверено | T002/T003/T044: isolated test DB/session setup and order-stable test cleanup. |
| F07 | Исправлено и проверено | T007/T008: install dependencies and clean-install checks. |
| F08 | Исправлено и проверено | T018: cancellation is observed without waiting for another LLM chunk. |
| F09 | Исправлено и проверено | T022: selected model follows nested delegation. |
| F10 | Исправлено и проверено | T023/T024: role/preset tool permissions and strict argument validation. |
| F11 | Исправлено и проверено | T025–T027: nested artifacts, citations, source ids, and partial-result completeness. |
| F12 | Исправлено и проверено | T028–T030: descendant permit handoff and bounded tree budgets. |
| F13 | Перенесено в T049–T051 | Vision-parts handoff and image-worker result/language improvements are explicitly post-stabilization development; they are not claimed as complete by T045. |
| F14 | Исправлено и проверено | T034: periodic reasoning draft flush and final flush lifecycle. |
| F15 | Исправлено и проверено | T035: idempotent client message id, retry envelope, durable acknowledgement boundary. |
| F16 | Исправлено и проверено | T037: cache-hit path avoids source BLOB read after ACL metadata check. |
| F17 | Исправлено и проверено | T043: duplicate context builder removed; normal/regenerate payload tests retained. |
| F18 | Исправлено и проверено | T038: defaults/examples aligned to deployed LLM/SD endpoints without overwriting user overrides. |
| F19 | Исправлено и проверено | T040: ambiguous SD timeout does not resend POST; safe connect retry remains bounded. |
| F20 | Исправлено и проверено | T031–T033: orphan subagent recovery, process identity, and PostgreSQL migration/data preservation. | F11 и F12: закрыты T025–T030, вложенные источники и ожидание permit проверены. F13: улучшения передачи vision-parts image-worker отложены в T049–T051 и не отмечены как завершённые в обязательном пакете. F14–F15: закрыты T034–T036; reasoning периодически сохраняется, отправка идемпотентна, подтверждение связано с durable commit. F16–F19: закрыты T037–T040, проверены cache hit без source BLOB, согласованные defaults, MCP shared executor и отсутствие повторного SD POST после неоднозначного timeout. F20: закрыта T031–T033; orphan recovery проверена с PostgreSQL migration/data preservation.
- Подтверждённое ограничение модели: configured name qwen36-40b-iq4xs-2x5060ti отсутствует в списке API models (qwen36-27b-mtp-q6k-2x5060ti), model_matches=false; сервис и alias отвечают, конфигурацию выбора не меняли.
- Перед выпуском active_turns=0, busy_workers=0, pending=0; web-chat active. Полная резервная копия и rollback source snapshot проверены (sha256 приведены выше).
- ./restart.sh restart выполнен 2026-10-22. После запуска read-only health: overall/LLM/SD/PostgreSQL/MCP/WD14 ok, active_turns=0, busy_workers=0, pending=0, live/configured workers=2/2. Свободно около 1.6 GB.
- Временный staging, тестовая БД/роль, mocks, synthetic uploads и tunnel удалены/остановлены. Существующие backups сохранены. Рабочее дерево содержит пользовательские изменения; ничего не коммитилось.
- C12–C15 и T045 завершены. Остались T046–T054 (9 задач развития после стабилизации); обязательный пакет T001–T045 закрыт.


## T046–T048 — управление деревом субагентов / feature 028 (2026-10-22)

- Добавлены model_name, retry lineage/input и unique retry source index миграцией c3d4e5f6a7b8; snapshots показывают дерево, роль, только явный brief, выбранную модель, длительность и безопасный итог.
- Отдельный cancel ограничен authenticated conversation/run, передаёт event только выбранной ветке и её наследуемым потомкам. Whole-turn Stop сохраняет прежнюю работу.
- Retry разрешён только для failed run, использует conversation turn manager, обычные role/depth/tree budgets/slots, создаёт новый UUID и замороженные inputs; unique DB index и endpoint precheck ограничивают одну прямую retry-попытку. Исходный run и siblings не переписываются. UI предупреждает о повторе внешнего действия.
- Targeted cancel/retry/history/UI tests прошли. PostgreSQL fresh upgrade и upgrade от bb33cc44dd55 поверх legacy terminal run сохранили succeeded/result; uq_subagent_runs_retry_of_run_id подтверждён.

## T049–T051 — scoped image-worker vision / feature 029 (2026-10-22)

- Image worker получает лишь доступные image attachments, принадлежащие текущему conversation и source user message, через обычные image_url parts и /llm URL. Foreign/missing вложения отбрасываются с bounded warning; base64/parent history не передаются.
- System prompt и детерминированный итог по SD-инструментам на русском разделяют создание, изменение и визуальную проверку. Любой SD output явно unverified, пока итоговый image сам не был отправлен в vision.
- Добавлен набор из 12 direct/delegated deterministic mock scenarios и runnable harness. Fixture totals: direct 12 calls/372 simulated ms/66.7% predefined completeness; delegated 31 calls/505 simulated ms/100% predefined completeness/7 fixture sources, четыре image cases и один cancel. Это сценарные mock values, не live performance measurement; параллельность не менялась.

## T052–T054 — документы, media sweep, context / feature 030 (2026-10-22)

- DOCX extractor сохраняет порядок body paragraph/table, маркирует строки и позиции ячеек.
- Orphan cleanup заменил cap 2,000 на UUID cursor pages по 250, сохраняет upload, freshness, references и db favorites; deletion flush делается пачками до 100. Regression с 2,005 свежими записями находит старый orphan дальше прежнего окна, favorite остаётся protected.
- LLM context budget по умолчанию 24,000 tokens, tiktoken model encoding когда известен, conservative 3.3 chars/token fallback для неизвестных/локальных моделей; image part получает большой fixed estimate. Все system/current-user parts pinned, tool-call/result exchange атомарен, старейшие группы удаляются первыми. Diagnostics включают estimated tokens, dropped group count, tokenizer и mandatory overflow; полный RAG chunk retrieval оставлен вне пакета.

## Итоговый isolated validation T046–T054

- Ruff clean для изменённых Python/test files; node --check clean для трёх затронутых JS файлов.
- Fixed evaluation harness завершился с 12 scenarios без сети/LLM/SD.
- В no-env isolated copy полный набор: **816 passed, 2 skipped, 7 deselected in 63.96s**.
- Fresh PostgreSQL alembic upgrade head завершился на c3d4e5f6a7b8; upgrade от предыдущего head поверх искусственной строки сохранил terminal status/result и создал unique retry index. Disposable PostgreSQL cluster и databases остановлены/удалены.
- Производственный rollout записан ниже; миграция применена только после проверенного полного backup.

## Контролируемый выпуск 023–030 / T001–T054 (2026-10-22)

- C12 browser acceptance для package 023 пройдена ранее на отдельном staging с собственной PostgreSQL, временным пользователем, loopback mock LLM/SD и отдельным туннелем; staging, роль, mocks, synthetic uploads и туннель затем удалены. Рабочие чаты и реальные LLM/SD не использовались.
- Перед production migration/restart удалены четыре проверенных дублирующих DB snapshots от 2026-10-16; сохранены pre-018, pre-019/020/022/027 и все более новые архивы. Свободное место выросло примерно с 1.4 до 5.0 GB.
- Полный backup (PostgreSQL + generated + uploads): /var/backups/web-chat/database/web-chat-db-20261022T051643Z.tar.gz, 1,027,469,156 bytes, SHA-256 fd0d8e21fd066852babde7786850c0e2a7aefc253d872cbf031b42e8bd9ce4fb; manifest и PostgreSQL dump проверены чтением tar.
- Кодовый rollback текущего грязного дерева: /var/backups/web-chat/pre-030-20261022/code/working-tree.tar.gz, 84,791,835 bytes, SHA-256 44b14183303887184afe4cfa4c954ee44769f7ba9af97f33abc6f54b57ac31f0; gzip/tar проверены, .env, .venv, runtime data и git metadata исключены.
- Production PostgreSQL мигрирована bb33cc44dd55 -> c3d4e5f6a7b8 через Alembic; alembic current подтверждает head.
- После ./restart.sh restart только для web-chat: /api/health = ok; LLM/SD/database/MCP/wd_tagger = ok; active generations 0, busy workers 0, pending 0. / и /gallery вернули HTTP 200. MCP streamable HTTP initialize и tools/list успешны, 9 tools. Сторонние LLM/SD не перезапускались.
- Финальная isolated проверка: 816 passed, 2 skipped, 7 deselected; Ruff и node --check прошли на изменённых файлах. Общий ruff check app tests всё ещё сообщает 100 замечаний по дереву; массово не форматировал старые/несвязанные файлы.
- Известное эксплуатационное ограничение оставлено явно: health API работает, но model_matches=false для настроенного alias; alias не менялся и модель не подменялась. Коммитов нет.


## Сопровождение и выравнивание 2026-11-26 (032/033)

Закрыта приёмка удаления субагентов (032), выполнен и выпущен пакет 033.
Исправлены сборка тестов, фильтрация старого дерева при явном content_json,
обнуление восстановленной неподтверждённой отправки в UI, DOM extractor dependency
на глобальный Element. Сохранение старого ответа до готовности regenerate закреплено
тестами ack/done; ожидания WebP-preview и image budget приведены к текущему контракту.
Цикл regenerate выделен в regenerate_turn.py, mobile sidebar — в sidebar-controller.js.

Полный isolated suite: 709 passed, 3 skipped, 7 deselected; Ruff clean.
PostgreSQL отдельно: 5 passed. JS: 9 passed; extension: 36 passed после чистого npm ci,
без необязательных saved-page fixtures и без skipped scenarios. Build и SQLite smoke OK.
UI с mock LLM/search: старая/новая беседа, send/regenerate/F5, источники поиска,
mobile open/Escape close. Настоящие SD/vision генерации не выполнялись.

Рабочая LLM_MODEL согласована с /v1/models: qwen38-davidau-turbo-cf-q4km-mtp;
model_matches=true, реальный completion HTTP 200. Health всех сервисов OK,
workers 2/2, pending 0; MCP содержит 7 прямых tools без spawn/fetch.
Все Python pins совпали с constraints; pip check clean. Extension metadata 1.0.4
согласована между manifest/package/lock. LLM/SD хосты не менялись.

Rollback исходников, исходного индекса Git и конфигурации сохранён в закрытом
каталоге /var/backups/web-chat/maintenance-20261126/. Владелец разрешил commit/push;
.env, runtime, backups и полные browser refs исключены из Git. Оставшиеся улучшения
и ограничение свободного диска (~3.3 GB) отражены в AUDIT-BACKLOG.md.


### Завершение публикации и перенос старых снимков

GitHub main опубликован: f96b3dd — проверенный snapshot накопленных изменений,
98285e4 — нормализация execute-bit у исходников расширений. Push выполнен через
уже авторизованный аккаунт Jawerka на компьютере владельца; секреты на CT не переносились.
Локальная рабочая копия находится в repository/ каталога хоста на Windows.

Восемь октябрьских rollback-каталогов (105 файлов, 3.88 GiB) перенесены в
server-backups/october-2026/ каталога хоста на Windows. Размер и SHA-256 каждого
файла проверены на обеих сторонах до удаления серверного дубликата. Свежие копии
в data/backups/database, /var/backups/web-chat/database и database-image-budget-20261125,
а также текущий maintenance rollback остались на CT. Свободно 7.3 GiB.
Манифест и путь копии сохранены в /var/backups/web-chat/maintenance-20261126/.
Временные тестовые службы остановлены, временные БД/окружение удалены,
результаты проверок сохранены в maintenance-20261126/test-results/.
Внешнее расписание PVE/NAS и восстановление на нём не проверялись.

## 2026-11-29 — выпуск пакетов 035–041

Пакеты 035–041 сохранены семью локальными коммитами до `4f254cf`; документационный итог добавляется отдельным коммитом (итого 8 впереди origin/main, без push). На CT107 поэтапно развернуты 037, 038, 039–040 и 041; серверные изменения 035/036 сохранены, рабочее дерево не сбрасывалось. Перед этапами созданы rollback-архивы `/var/backups/web-chat/rollback-037-20261129T043858Z.tar.gz`, `rollback-038-20261129T045123Z.tar.gz`, `rollback-039-040-20261129T045629Z.tar.gz`, `rollback-041-20261129T045912Z.tar.gz` (код, без `.env`, `.venv` и пользовательских данных).

Проверки: финальный изолированный Python suite на Linux — 765 passed, 3 skipped; Node — 42 passed; Ruff — clean. На переходе пакета 041 один старый серверный тест макросов получил 503 из-за включённого fail-closed admin-контроля и тестового клиента без admin override; тест синхронизирован с `admin_client`, повторный полный прогон прошёл. `pip check` — без ошибок. После каждого этапа сервис активен; финальные `/login` = 200, `/api/health` = 200 и MCP без токена = 401.

Перед выпуском создан полный зашифрованный архив `/var/backups/web-chat/database/web-chat-db-20261129T043311Z.tar.gz.age`, SHA-256 `619036432544f20044cc125d7b3e2d732e16529953902ec01d9199ad7f13834e`, recipient `age1cc50hqxx78da6h2ua4vr4r2mm2vl6pm6nvak33cv4wzwjpfv55ps06j8f2`. Private key остался на рабочем компьютере. Restore rehearsal выполнен потоком в отдельную PostgreSQL БД; получено 1084 MB, 28 бесед, 87 сообщений, 28 вложений, 4 пресета и 33 макроса. Временная БД удалена. Старые plaintext архивы оставлены по решению владельца с режимом 600. На диске CT после удаления тестовой БД — около 2.8 GiB свободно; `.venv-pre041` и `requirements-before-041-20261129.txt` сохранены для возврата зависимостей.

Для MCP настроен nftables: 8091 разрешён loopback, LAN `192.168.88.0/24` и WireGuard `10.99.99.0/24`, остальные источники блокируются. С Windows LAN-путь проверен ответом 401. CT `wg-home` имеет свежий peer handshake, но на рабочем компьютере нет маршрута до `10.99.99.9`, поэтому внешний WG-запрос на 8091 не проверен end-to-end. Новый systemd unit активен с `NoNewPrivileges`, `PrivateTmp`, `ProtectSystem=full` и защитой kernel-параметров.

Состояние SD не менялось агентом. В аудите 28.11 итоговый checkpoint был NovaFurryAMV60; текущие health и read-only `/sdapi/v1/options` показывают `novaFurryXL_ilV180A.safetensors [56d4db7a9e]`. На момент проверки WebUI сообщал активный batch 2/10. Причина смены между снимками неизвестна; текущее состояние подтверждено непосредственно у WebUI, генерацию не останавливали.

Визуальная browser-приёмка пакетов 038–040 (включая viewport 1440/390 и сценарии UI) не завершена: Windows computer-use helper остановился, поскольку не смог надёжно определить текущий URL; UI-действия не выполнялись. Администраторский пароль владелец должен сменить вручную. Сервис после финальной проверки оставлен активным.

## 2026-11-29 — UX-приёмка 035–041 и освобождение CT107

Браузерная приёмка выполнена частично в доступном окне in-app browser (`http://192.168.88.38:8090/`, фактическая область около 894×532). Средствами текущей браузерной сессии нельзя задать независимый viewport 1440×900 и 390×844, поэтому эти два целевых размера и проверка reduced-motion в эмуляции не подтверждены. CSS поддерживает `prefers-reduced-motion: reduce` (usability.css, tokens.css, shared-ui.css, chat-sidebar.css, chat-messages.css, chat-composer.css); настройка ОС не менялась. Сценарии выполнялись в уже существовавшей беседе с тестовыми сообщениями `[UX-TEST]`, отдельную тестовую беседу открыть не удалось. Скриншоты оценивались в браузере; отдельные файлы доказательств не сохранялись.

- Режим создания: генерации на 1 и 4 изображения завершились; четырёхкадровый запрос показал четыре готовых изображения и карточки-превью. Отмена отдельного тестового запроса `[UX-TEST] one simple blue circle on white, square, no text, count 1` нажатием «Стоп» завершилась: баннер «Отмена запроса…» и индикатор остановки исчезли, ответа/нового изображения не появилось. Тестовый запрос остался в беседе.
- Markdown с заголовком, fenced Python-кодом и нумерованным списком отображается корректно.
- Удаление сообщения с отменой проверено ранее: второе нажатие не выполнялось, действие отменено, сообщение осталось.
- Кнопка «Прикрепить это изображение к сообщению» на готовом изображении показала `Cannot read properties of undefined (reading '_composerDraftId')`. Это подтверждённый дефект img2img/прикрепления; исправления не вносились.
- Галерея загрузок открылась, карточки и lightbox работают. В просмотренном lightbox параметры генерации не отображаются.
- Переключатель темы вручную меняет тёмную и светлую темы. Автоматическое применение значения «Системная» отдельно не подтверждено текущим браузерным управлением. Клавиатурная навигация переводит фокус на кнопки действий беседы, видимый фокус есть; кнопку удаления не активировали.
- На боковой панели текст названий бесед выглядит как будто выделенным серой заливкой только под буквами. Эффект сохранялся после перезагрузки и при смене темы; стиль `.conv-item-title` задаёт прозрачный фон. Вероятен артефакт выделения текста браузером/средства управления; подтвердить в обычном браузере не удалось. Названия и беседы не изменялись.

### CT107 — архивы и место

Три незашифрованных архива отсутствовали локально под теми же именами. Каждый был скопирован в `server-backups/october-2026/`, SHA-256 локального файла сравнен с CT107 и совпал; только после этого серверный дубликат удалён:

- `web-chat-db-20261022T051643Z.tar.gz` — `fd0d8e21fd066852babde7786850c0e2a7aefc253d872cbf031b42e8bd9ce4fb`.
- `web-chat-db-20261021T222345Z.tar.gz` — `21fbca6d8f92f1b8ee382366ca7e5d18ee0502079bc30d784eb9905679fe61d9`.
- `web-chat-db-20261021T221048Z.tar.gz` — `ee18bd3237a1c2065e32620680636d29a88ed24908039194233dfb11473ad6b2`.

Свободное место CT107 выросло с 2.8 GiB (88%) до 5.7 GiB (75%). Зашифрованный бэкап и текущий rollback 041 сохранены. Rollback 037, 038 и 039–040 пока оставлены, так как целевые размеры viewport приёмки не удалось проверить. После полноценной проверки при 1440×900 и 390×844 их можно удалить по исходному плану.

### Уточнение checkpoint

Причина разницы checkpoint установлена: аудит от 28 ноября переключал общий checkpoint Forge и оставил `NovaFurryAMV60`; текущий `novaFurryXL_ilV180A` — общее состояние Forge, доступное всем подключённым клиентам. Это не дефект web-chat. Во время этой приёмки checkpoint не менялся, чужие генерации не прерывались.

Код не менялся. Пароль `admin` владельцу по-прежнему нужно сменить вручную.

## 2026-11-29 — hotfix 042 и UX-приёмка

Исправлено прикрепление DB-ассетов: `getDraftId(this)` теперь получает текущий composer; добавлена JS-регрессия. Обновлена версия ресурсов страницы для актуальных CSS/JS панели, sidebar, lightbox и тем. Панель режимов оформлена как компактная сегментированная карточка с активным состоянием, подсказкой и responsive-правилами; дублирующий нативный select скрыт из UI и клавиатурного фокуса. После смены cache-bust на сервере проверено, что заголовки `.conv-item-title` вычисляются с прозрачным фоном.

Для встроенного MCP отключена повторная настройка Uvicorn log handlers, а после bind восстановлены root и `app.*` уровни/состояния. Последний диагностический `[UX-TEST]` вызов записал `SD txt2img запрос` в оба канала: `journalctl -u web-chat` и `/root/web-chat/logs/web-chat.log`. В проверке браузером прикрепление готового DB-кадра появилось в composer; lightbox показал параметры генерации. Светлая и тёмная темы проверены, режимы и сообщения не перекрываются при фактической области 1422×800.

Проверки локально: Python 768 passed, 5 skipped; Node 45 passed; Ruff по изменённым Python-файлам чистый. Rollback-042 `/var/backups/web-chat/rollback-042-20261129T063159Z.tar.gz` до выкладки сверялся по SHA-256 (`ff248f781ed9f182f32969bfa53b66326e9f68c7d6b684311a65644e4f4e34d0`), права 600. На CT107 развернуты файлы по SHA-256; перезапущен только `web-chat`. Health после перезапуска — ok, MCP без токена — 401. Checkpoint не менялся.

Ограничение браузера: viewport остаётся 1422×800, попытки эмуляции 1440×900 и 390×844 не применяются. Поэтому mobile/целевые размеры и reduced-motion в браузере пока не подтверждены. Удаление rollback-037/038/039-040 отложено до полной responsive-приёмки; rollback-041, rollback-042 и зашифрованный бэкап сохранены. На диске CT107 около 3.25 GiB свободно (86% занято). Пароль `admin` владелец меняет вручную.

### Дополнение — хранение и responsive-проверка

Responsive-приёмка выполнена на точных размерах. Вкладка работает при масштабе 90%, поэтому эмуляция была откалибрована: запрос 1296×810 дал CSS viewport 1440×900, запрос 351×760 — 390×844. На desktop панель режимов и лента не перекрываются; на мобильном нет горизонтальной прокрутки, изображения располагаются столбцом, поле ввода остаётся видимым. Светлая и тёмная темы проверены; «Системная» следует системной тёмной схеме. Проверку `prefers-reduced-motion: reduce` выполнить не удалось: DevTools в доступной IAB-вкладке не открывается, настройку ОС не меняли.

Найденный незашифрованный архив `/var/backups/web-chat/database-image-budget-20261125/web-chat-db-20261125T191921Z.tar.gz` (1,266,861,124 bytes, mode 644) скопирован в `server-backups/november-2026/`. SHA-256 источника и копии совпал: `b33af2da68a63d31e1c1159e91b1a354278d289a160690a96d59c6d1817a92f0`. После сверки серверная копия удалена. На CT107 удалены staging-каталоги выпусков 037–042, временные Linux-test и pytest-каталоги/остатки, перечисленные при инвентаризации. `/tmp` уменьшился примерно с 1.7 GiB до 27 MiB. После удаления rollback-037/038/039-040 и `.venv-pre041` свободно 6.7 GiB (71% занято). Rollback-041/042 и свежий зашифрованный backup остаются. `.venv-042` оставлен на месте по ранее указанному условию подтверждения; правило `.venv-*/` добавлено в `.gitignore`.

## 2026-11-29 — продолжение выпуска 043

Изменено поведение «Нового чата»: если текущая беседа пустая, кнопка оставляет
её открытой и фокусирует composer. Иначе каждый клик создаёт новую беседу;
прошлые пустые записи не выбираются. Скрипт получил cache-bust
`-new-chat-043`. В браузере из непустой беседы созданы две разные беседы
(`a115b8ea-3c69-4728-b123-e0f9449216ed` и
`1d938c84-cc4d-46ce-b557-1c65281560bd`); повторное нажатие в текущей пустой
беседе сохранило тот же ID.

Перед заменой файлов создан закрытый rollback `/var/backups/web-chat/rollback-043-new-chat-pre-20261129T120000Z.tar.gz` (режим 600, 18,539 bytes), SHA-256 `615f42ae6dd97a3b570b722a0608d4fc80852ea65374fcd376c23b4624deb0f1`. `chat-conversations.js` и `chat.html` сверены по SHA-256 после копирования. Перезапущен только `web-chat`; сервис active, `/api/health` OK, MCP без токена — 401. В браузере проверен URL со свежей версией `chat-conversations.js`.

Локальные проверки после правки: Node 58 passed, Python 768 passed / 5 skipped,
Ruff clean. В новых `[UX-TEST]` беседах выполнена одна генерация и один вызов
`count=4`; оба завершились, в пакете сохранены четыре кадра. Во время генерации
четвёртого кадра были видны три уже готовых изображения и статус текущего кадра.
Из-за фиксированной нижней панели превью четвёртого слота в этот момент нельзя
было уверенно рассмотреть; восстановление активного превью после F5 не проверено.
Автоматическая регрессия сохранения превью проходит.

Checkpoint Forge `novaFurryXL_ilV180A` не менялся; перед тестами чужих активных
генераций не было. После тестов health показал ноль активных генераций. Свободно
около 6.68 GiB.

Повторная приёмка при 1440×900 и 390×844, светлой/тёмной/системной теме и
`prefers-reduced-motion` не выполнена в этой IAB-сессии: её фактическая область
1422×800. Оставлено открытым для следующего прохода; браузерная проверка 042
при целевых размерах была записана отдельно выше.

### Итоговая приёмка 043 — 2026-11-29

Завершены исправления бюджета генерации, создания новой беседы, компактной
панели режимов, единого статуса reasoning, контраста пользовательского
сообщения и мобильного смещения панели. Внешняя оболочка панели полностью
прозрачна и без рамки/тени; сами сегменты остаются оформленными. В мобильном
viewport 390×844 заголовок заканчивается на 52.7 px, панель начинается на
58.0 px, лента начинается после панели, горизонтальной прокрутки нет, composer
виден. В desktop viewport 1441×900 также нет горизонтальной прокрутки.
Светлая, тёмная и системная темы проверены; контраст белого текста сохранён на
синих градиентах пользовательского сообщения. Системная тема соответствует
тёмной теме этого компьютера. Эмуляцию `prefers-reduced-motion` в IAB выполнить
не удалось.

В `[UX-TEST]` выполнены пакеты `count=4` и одиночные генерации; четыре кадра
сохраняются в истории. Проверка F5 была выполнена в ходе пакета, но генерация
закончилась до того, как превью можно было визуально подтвердить после
reconnect. По слоям подтверждено, что Forge отдаёт `current_image`,
`fetch_sd_progress` строит data URL, а обычный progress передаёт его через
WebSocket. Найден пропуск в snapshot для reconnect: `generation-status`
отбрасывал последний preview, а UI resume не передавал его в строку статуса.
Оба участка исправлены; Python и JS регрессии проверяют передачу поля.
Мгновенный preview после реального F5 остаётся визуально неподтверждённым.

После исправлений полный локальный прогон: Python 768 passed / 5 skipped,
Node 60/60, Ruff clean. Последний точечный rollback перед обновлением resume:
`/var/backups/web-chat/rollback-043-preview-resume-pre-20261129T1223Z.tar.gz`,
SHA-256 `278ebea843b9d13c6946274d19fe207f5ac2ccd37d1337d94f33a1f70677d748`,
mode 600. `static/js/chat.js` и `app/services/generation_state.py` на CT107
сверены с локальными SHA-256; после выкладки перезапущен только `web-chat`.
Health снова `ok`, LLM/SD `ok`, активных генераций 0. Checkpoint SD и настройки
не менялись. Коммит и push не выполнялись.

### Закрытие 043 — браузерная приёмка превью и reduced-motion

Первый пакет `count=4` повторил дефект: слот кадра ни разу не стал видимым,
строка статуса стояла на 0%. Браузер получил только стартовые события
`progress`, а серверный `last_progress` тоже не менялся. Значит, сервер не
отправлял снимки SD. Причина — неполная выкладка 038: на CT107 оставался старый
`app/integrations/sd_progress.py` без аргумента `include_preview`, тогда как
развёрнутый `tool_executor.py` его передаёт. Каждый опрос падал с `TypeError`,
который глотал `except Exception`. Полная сверка 258 файлов кода с CT107 нашла
ещё два отставших файла 038/035: `static/js/chat/streaming-controller.js` (не
вызывался `enhanceCodeCopyButtons`) и `static/js/gallery-filters.js` (без
`filterItems`, фильтры галереи не применялись). Все три выложены из `main`.
В цикле опроса первый сбой теперь пишется в журнал как WARNING с traceback,
последующие — как DEBUG. Регрессии в `tests/test_sd_interrupt.py` проверяют,
что превью из снимка доходит до `emit`, а также что сбой логируется и не
останавливает опрос.

При проверке reduced-motion выяснилось: браузер держал `tokens.css` от 28 июня.
Файл подключён без `?v=`, сервер не отправлял `Cache-Control`, и Chrome кешировал
его эвристически. Глобальный сброс анимаций из `tokens.css` до клиента не
доходил. `/static` теперь отдаётся с `Cache-Control: no-cache` (ETag/304
сохраняются), а все неверсионированные ссылки в шести шаблонах получили
`?v={{ asset_rev }}`. `asset_rev` — максимальный mtime файлов `static/`,
считается при старте. Регрессии в `tests/test_pages.py`.

Приёмка выполнена в IAB через `Runtime.evaluate` по вычисленному состоянию DOM.
Нижняя панель не мешала. Тестовые беседы `[UX-TEST]`: «Зелёный треугольник
на белом фоне» и «жёлтых звёзд».

- Слот кадра, пакет `count=4`, steps 30: на кадрах 1–4
  `.message-generation-slot-preview` имел `hidden=false`, `display:block`,
  ширину 664 px и `src` `data:image/webp`. Видимых замеров: кадр 2/4 — 9 из 9,
  кадр 3/4 — 8 из 9. Пустые замеры приходятся на начало кадра до первого шага.
  Пришло 81 событие `progress`, 34 из них с превью.
- F5 посреди пакета: перезагрузка на кадре 1/4. С первого замера после загрузки
  и все следующие 8 с `.message-status-preview-wrap` был видим (`display:block`)
  с превью `data:image/webp` шириной 665 px. Слот после resume не
  восстанавливается, превью показывается в строке статуса, как задано в
  спецификации. Модель взяла около 22 шагов вместо запрошенных 80, но кадр 1
  ещё шёл.
- `prefers-reduced-motion`: CDP `Emulation.setEmulatedMedia` работает в IAB,
  DevTools и настройки ОС не понадобились. Без эмуляции точки статуса
  анимируются `messageStatusDot 1.1s infinite`, переходы 0.15–0.2 с. С `reduce`
  у точек `animation: none` и `opacity 0.7`, у пунктов бесед, кнопки отправки и
  панели режимов `transition-duration` 0.01 мс. После проверки эмуляция сброшена.
- Галерея получила `gallery-filters.js?v=…` с `filterItems`.

Выкладка шла тремя шагами, перед каждым — закрытый rollback (mode 600) и
проверка, что активных генераций нет:

- `rollback-043-sd-progress-pre-20261129T0947Z.tar.gz`, SHA-256
  `6d94a270161133bdc099a96450d079c713fcb88d2a36f6a27a3ba190b0dad44f`:
  `sd_progress.py`, `tool_executor.py`, `streaming-controller.js`,
  `gallery-filters.js`.
- `rollback-043-static-cache-pre-20261129T0959Z.tar.gz`, SHA-256
  `5ca398b3b83d7a17fc00fb0f09906837bf42a83fcd417e8f523546eae17c2dbe`:
  `app/main.py`.
- `rollback-043-asset-rev-pre-20261129T1003Z.tar.gz`, SHA-256
  `46d9e73644b12db020ff7e1a71ead3ad8d2ef613f83c441f899e488aef704eaf`:
  `pages.py`, `gallery.py`, `gallery_uploads.py`, шесть шаблонов. Новый
  `app/api/static_assets.py` при откате удалить.

Файлы на CT107 сверены по SHA-256 с LF-копиями. После каждого шага перезапущен
только `web-chat`: health `ok`, LLM/SD `ok`, MCP без токена 401, `/login` 200.
Локально: Python 772 passed / 5 skipped (Windows, `PYTHONUTF8=1` для
bootstrap-тестов), Node 60/60, `ruff check app tests` clean. Checkpoint
`novaFurryXL_ilV180A` и настройки SD не менялись, чужих генераций не было.
Временные диагностические файлы в `/tmp` удалены. Свободно 6.9 GiB.

### Дизайн по изображениям владельца (2026-11-29)
Убрана верхняя полоса; режим выбирается компактным списком справа от ввода.
Скрыты номера карточек; размышления располагаются перед статусом и превью.
Проверены готовые сообщения и выбор режимов в браузере, включая 390×844.
18 JS-проверок passed. Live SD в этом проходе не запускался.
Развернуто на CT107; health 200. Rollback: /var/backups/web-chat/rollback-design-20261129.tar.gz.

### Компактная сетка preview (2026-11-29)
Preview и готовые кадры имеют одинаковые квадратные ячейки общей grid;
текущий слот следует после готовых кадров. При переводе preview в слот
очищается старый status preview. Резервный status preview ограничен одной карточкой.
21 JS-проверка passed; в браузере подтверждены три равные колонки по 212.33px
для готовых ответов с 4 и 8 кадрами. Новая SD-генерация не запускалась.
Health после выкладки OK. Rollback: /var/backups/web-chat/rollback-preview-grid-20261129.tar.gz.

### Стабильность карточки и индикатора (2026-11-29)
Убрано prepend(status) из showProgress: progress больше не перемещает DOM-поддерево
с анимацией точек. Геометрия карточки унифицирована для всех фаз, переходы
width/padding/status отключены; процент имеет постоянную минимальную ширину.
23 JS-проверки passed; health после выкладки OK. Живой переход SD требует
проверки на следующей генерации владельца.
Rollback: /var/backups/web-chat/rollback-stable-status-20261129.tar.gz.

### Полная проверка composer — 2026-11-29
336 итоговых сочетаний размера/режима/состояния/темы и 40 проверок форматов; 72 JS passed. Исправлены выход панели img2img за экран и несжатие textarea после длинного текста (CSS height transition мешал scrollHeight). Подробности: docs/COMPOSER-VISUAL-QA-2026-11-29.md. Реальные мобильные клавиатуры и Safari не проверялись.
