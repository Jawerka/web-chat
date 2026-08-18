# Контракт UI: стабильность стрима и info-баннер

Поведенческий контракт фронта. Новых REST/WS кадров нет.

## Пузырь

- `_streamBubbleHasBody` истинен, если в DOM есть `.message-reasoning`, непустой `.message-bubble` или картинки в `.message-images` (классы `has-*` — дополнительный сигнал, не единственный).
- `showProgress` и live-статус субагентов добавляют `waiting` **только** если `_streamBubbleHasBody` ложен (`add('waiting')` только в этой ветке). При живом блоке размышлений `waiting` MUST NOT вешаться.
- Если в `showProgress` не изменились label/detail/stage/percent, classList пузыря не трогать (нет рецидива `waiting` на том же снимке).
- CSS: селектор `.chat-message.assistant` (без `waiting`/`is-busy`) задаёт `margin-top: var(--space-2)` в светлой и тёмной теме. Тот же токен у waiting/busy — зазор не зависит от занятости.
- CSS: широкий busy (`.streaming.is-busy` + `has-reasoning`/`has-content`/`has-images` или `:has(.message-reasoning)`) **не** анимирует `width` / `max-width` / `padding` и не зависит от класса `waiting`.
- Узкий waiting 008: `.streaming.is-busy:not(.has-content):not(.has-images):not(.has-reasoning):not(:has(.message-reasoning))` остаётся `width: fit-content`.
- `.chat-message.user { margin-top }` этой фичей не меняется.
- Класс `has-reasoning-wait` не вводится.

## Reasoning / progress scroll

- `WebChatStreaming.onReasoningDelta` вызывает прокрутку ленты только если `offsetHeight` пузыря изменился.
- `showProgress` / `onProgress` вызывают прокрутку ленты только если `offsetHeight` пузыря ответа изменился.

## Info-баннер

- `showInfo(msg)` без второго аргумента скрывается по таймеру > 0 (~4000 мс).
- Повтор того же текста при уже видимом `is-info` не снимает/не вешает `hidden` заново.
- `ensureBeforeSend` в `finally` вызывает hide, только если баннер в состоянии `is-info`.
