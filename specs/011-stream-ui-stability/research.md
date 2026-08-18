# Research: 011-stream-ui-stability

Связь: waiting-pill и верхний зазор — [008-subagent-ui-visibility](../008-subagent-ui-visibility/spec.md) US4; статус прогрева перед отправкой — [006-ops-hygiene](../006-ops-hygiene/spec.md) US2. Маркеров `[NEEDS CLARIFICATION]` нет.

## 1. Почему пузырь прыгает

**Decision**: Не вешать класс `waiting` в `showProgress` / `_renderSubagentStatus`, если уже есть `has-reasoning` / `has-content` / `has-images`. На широком busy-пузыре (`streaming.is-busy` + одно из этих трёх) отключить CSS `transition` для `width`/`max-width`/`padding`. Верхний `margin-top: var(--space-2)` повесить на сам широкий busy, а не только на `.waiting`.

**Rationale**: `showProgress` безусловно добавляет `waiting`; `onReasoningDelta` снимает его. При `has-reasoning` compact-pill (`fit-content`) не действует, а `margin-top` остаётся только у `.waiting` — отсюда вертикальный прыжок ~8px на каждом poll/progress. `transition: width 0.28s` анимирует первый переход pill → 90%.

**Alternatives considered**:

- Убрать `waiting` из `showProgress` всегда — сломает узкий pill до появления тела.
- Анимировать только opacity — не лечит прыжок margin-top.

## 2. Прокрутка reasoning

**Decision**: В `onReasoningDelta` запомнить `offsetHeight` до рендера; вызывать `_scheduleScrollToBottom` только если высота изменилась (первый блок или развёрнутый `<details>` растёт).

**Rationale**: Свёрнутый блок размышлений не меняет высоту на каждый токен, но текущий код скроллит ленту всегда.

**Alternatives considered**: Debounce скролла — всё равно дёргает, если height стабилен; лучше не вызывать.

## 3. Info-баннер

**Decision**: `showInfo` по умолчанию `autoHideMs = 4000`. Если баннер уже `is-info`, не hidden, текст тот же — не трогать классы (нет рестарта animation). В `ensureBeforeSend` `finally`: если баннер всё ещё `is-info` — `hideError()`. Ошибку/успех не трогать.

**Rationale**: Сейчас `showInfo(msg)` без таймера; `quiet: true` не прячет leftover. CSS `animation` на `.error-banner` рестартится при churn классов.

**Alternatives considered**: Только `finally` без таймера — при долгом прогреве баннер висит минутами (жалоба оператора). Только таймер без `finally` — быстрый прогрев оставляет баннер до 4 с поверх стрима; оба вместе = SC-002 «что раньше».

## 4. Почему прыгает пузырь реплики оператора

**Decision**: `margin-top: var(--space-2)` на `.chat-message.assistant` всегда (светлая и тёмная тема), как у `.chat-message.user`. Правила waiting/busy оставляют тот же токен — зазор не зависит от `waiting`/`is-busy` и не схлопывается в `_settleStreamElement`. `showProgress` / `onProgress`: скролл ленты только если `offsetHeight` пузыря ответа изменился. `margin-top` пользователя не менять.

**Rationale**: У user отступ статичен (008). Прыжок на экране — прилипание к низу плюс зазор ассистента, который есть только на busy/waiting и снимается в `hideProgress` и при settle (−8px / +8px). Кадры progress скроллили ленту даже при стабильной высоте.

**Alternatives considered**:

- Убрать `margin-top` у user — не лечит зазор до ответа и ломает 008 FR-013.
- Только широкий busy (US1) — после settle и при снятии `is-busy` зазор всё равно скачет.

## 5. Рецидив `waiting` при живых размышлениях

**Decision**: Тело пузыря определять по DOM (`.message-reasoning`, непустой `.message-bubble`, дети `.message-images`), а не только по `classList`. Узкий pill дополнить `:not(:has(.message-reasoning))`. Широкий busy — ещё и `:has(.message-reasoning)`, без зависимости от `waiting`. Если label/detail/stage/percent в `showProgress` не изменились — не трогать classList.

**Rationale**: Класса `has-reasoning-wait` нет: это `has-reasoning` + снова повешенный `waiting`. `_streamBubbleHasBody` смотрел только классы; опрос/`_syncAssistantLayoutClasses` на кадр снимает `has-reasoning` → `showProgress` снова вешает `waiting` → другой padding (~10px vs ~16px) и `width: fit-content`, transition 0.25–0.28 с. Ритм «раз в секунду» — совпадение опросов (~2 с / ~3.5 с) с анимацией.

**Alternatives considered**:

- Ввести класс `has-reasoning-wait` — маскирует гонку, не лечит источник.
- Убрать `waiting` из `showProgress` всегда — сломает узкий pill до тела.
