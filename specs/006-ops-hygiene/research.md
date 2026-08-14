# Research: 006-ops-hygiene

## 1. Пустой `thumbs/` после retention

**Decision**: (a) `_prune_empty_dirs(GENERATED_ROOT)` не удаляет `GENERATED_THUMB_ROOT`; (b) `make_thumbnail` делает `mkdir(parents=True, exist_ok=True)` перед записью.

**Rationale**: `retention_loop` при старте вызывает `run_filesystem_cleanup` → `cleanup_directory_by_mtime(GENERATED_ROOT)` → prune пустых подкаталогов. `thumbs/` пустой (файлы ingest'ятся в БД и unlink) → `rmdir`. `Path.write_bytes` родительский каталог не создаёт → ERROR. Превью чата уже в `MediaAsset.thumb_data`, поэтому генерация «успешна» для оператора.

**Alternatives considered**:
- Только mkdir в `make_thumbnail` — ERROR пропадёт, но каталог снова исчезнет до первой генерации; два слоя надёжнее.
- Не вызывать retention при старте — меняет эксплуатацию, вне scope.
- Хранить превью только в БД и убрать диск — шире AUDIT, не эта фича.

## 2. Busy: реплика теряется

**Decision**: Не очередь. При WS `error` с `code=busy`: показать предупреждение, вернуть текст в composer, убрать оптимистичный user-bubble, **не** вызывать `endStreaming()`. Composer остаётся заблокированным, пока `streaming`, серверный `in_progress` **или** клиентский `_sendInFlight`. После `done` — обычная отправка.

Клиент ставит `_sendInFlight` **синхронно** в начале `sendMessage` / `runRegenerate` (до любых `await`). `ensureBeforeSend` сразу вызывает `beginPreloadSession` (кнопка недоступна на время `GET /api/health` и `sd-ready`). Если нужен прогрев — `onProgress` показывает статус даже при автозагрузке перед отправкой.

**Rationale**: `send-controller.js` раньше ждал health + sd-ready + warmup + сокет (до 25 с) **до** `startStreaming()`. Кнопка оставалась активной, второй клик слал второй `user_message` → WARN `busy` на бэкенде. `onWsError` для любого кода вызывал `endStreaming()` — это разблокировало отправку, хотя первый ход на сервере жив. На приёмке 005 PNG уже был в ленте, LLM ещё писал «готово».

**Alternatives considered**:
- Очередь одной реплики до `done` — удобнее, но новые гонки с cancel/regenerate; spec Assumptions явно исключает.
- Снимать busy после первой картинки — параллельный ход во время финального LLM, запрещено FR-004.
- Убрать health/sd-ready перед отправкой — быстрее пузырь, но риск старта хода на холодных моделях; вне этой доработки (Assumptions: проверки остаются).

## 3. Прогрев 401 с loopback

**Decision**: (1) Алиас `POST /api/sd-warmup` → тот же handler, что `POST /api/config/sd-warmup`. (2) В `SessionAuthMiddleware`: если путь прогрева и IP клиента — loopback, пропустить без cookie. (3) Не добавлять warmup в `_TRUSTED_PATH_*` (иначе без сессии смогут LLM/SD-хосты из trusted list).

**Rationale**: 401 на `POST /api/sd-warmup` — middleware срабатывает **до** роутинга; такого маршрута нет (есть только `/api/config/sd-warmup`). Quickstart 005 указал короткий путь. UI с cookie бьёт в `/api/config/sd-warmup` → 200. Loopback-исключение закрывает curl/скрипты на самом хосте без ослабления LAN.

**Alternatives considered**:
- Только поправить quickstart на `/api/config/sd-warmup` — curl с 127.0.0.1 всё равно 401 при `AUTH_ENABLED`.
- Сделать `/api/sd-warmup` публичным для всех — нарушает FR-009.
- Trusted internal path — слишком широко (IP LLM/SD).
