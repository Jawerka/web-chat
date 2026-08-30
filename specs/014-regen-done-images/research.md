# Research: 014-regen-done-images

## R1 — Fast-path finalize для regenerate

**Decision**: Убрать условие `!hadRegenerate` в `onTurnDone`. При `assistantMessageId && hasLiveStream` regenerate идёт тем же путём, что обычный Send: `_syncFinalAssistantText` → `_finalizeStreamRow` → `afterReload` → `_syncAssistantImagesToDom`.

**Rationale**: Главный клиентский фактор пустой сетки. Медленный путь берёт `messageId` из `streamRow.dataset` (часто пусто до `assistant_draft`), зовёт `loadMessages` без `force`, затем `endStreaming` обнуляет live-grid.

**Alternatives considered**:
- Оставить ветку regenerate и чинить только `_completeGenerationUi` — дублирование логики, легко снова разъехаться с Send.
- Всегда `loadMessages({ force: true })` — тяжелее и убивает live-grid при keepTempStream.

## R2 — `_awaitingGenerationAck` не для regenerate

**Decision**: `startStreaming({ expectUserAck = true })`. `runRegenerate` передаёт `expectUserAck: false`. В `onAck` при `_regenerating`: `this._awaitingGenerationAck = false; return;` (пузырь user не трогать).

**Rationale**: Regenerate не создаёт user-реплику; ack всё равно приходит. Сейчас клиент глотает ack и оставляет флаг → `_hasUnackedOptimisticSend` блокирует idle-complete (012) и `loadMessages` держит temp-строку без `messageId`.

**Alternatives considered**:
- Не слать ack с сервера на regenerate — ломает внешних слушателей / контракт WS.
- Считать regenerate «acked» в `runRegenerate` до WS — гонка, если send упадёт.

## R3 — Finalize по `assistant_message_id` из `done`, один `endStreaming`

**Decision**: `_completeGenerationUi({ assistantMessageId, endStream })` привязывает строку к id из кадра `done` (`_ensureStreamBoundToMessageId`) до reload. Из `onTurnDone` передаём `endStream: false`: `endStreaming` только в `afterReload`. Прочие вызовы оставляют `endStream: true` (reconnect/sync).

**Rationale**: Двойной `endStreaming` обнуляет `streamRow`/`streamImagesEl` до sync. `_findRow(assistantMessageId)` не находит строку, если id не был проставлен.

**Alternatives considered**:
- Не вызывать `endStreaming` в `afterReload` — fast-path Send тогда не снимет streaming.
- Всегда брать только `streamRow.dataset.messageId` — ломается, если `assistant_draft` не пришёл.

## R4 — Retry sync картинок, не commit-before-done

**Decision**: `_syncAssistantImagesToDom(messageId, { retries })`: если URL пуст — пауза ~150–250 мс и повтор (1–2 раза). `session.commit()` перед `emit("done")` **не** делаем в 014.

**Rationale**: Конституция IV / минимальный scope. Гонка commit реальна, но обычный Send маскирует её live WS `image`. Клиентский retry закрывает FR-003 без смены порядка WS/DB для всех ходов.

**Alternatives considered**:
- `commit` перед `done` — отдельная задача + pytest orchestrator; риск регрессии resume/F5.
- Только `loadMessages({ force: true })` без retry — не поможет, если GET ещё до commit.

## R5 — Граница с 012 и 013

**Decision**: 012 не расширять: `expectUserAck` по умолчанию `true` для Send. 013 не расширять: lock/`nestedFromSend`/skip-журнал без изменений.

**Rationale**: Разные FR. 013 — старт хода; 014 — отображение после `done`.
