# Data Model: 011-stream-ui-stability

Новых сущностей БД, полей `content_json` и HTTP/WS-контрактов нет.

Наблюдаемые классы UI (уже существуют):

| Класс | Смысл | Изменение 011 |
|-------|--------|----------------|
| `waiting` | узкий pill до тела ответа | не возвращать, если в DOM есть `.message-reasoning` / непустой bubble / картинки (классы `has-*` — доп. сигнал) |
| `is-busy` | индикатор занятости | не включает и не выключает `margin-top` ответа |
| `has-reasoning` / `has-content` / `has-images` | широкий пузырь | верхний зазор стабилен; без transition ширины; широкий вид также при `:has(.message-reasoning)` |
| `.message-reasoning` | блок размышлений в DOM | узкий pill не применяется (`:not(:has(.message-reasoning))`) |
| `.chat-message.assistant` | пузырь ответа | постоянный `margin-top: var(--space-2)` (и после settle) |
| `error-banner is-info` | информационный статус | автоскрытие ~4 с; leftover hide после автопрогрева |
