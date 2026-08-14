# Data Model: 006-ops-hygiene

Новых таблиц нет.

## Каталог превью (диск)

| Поле | Смысл | Инвариант |
|------|--------|-----------|
| Корень | `data/generated/` | файлы PNG до ingest, затем unlink |
| Превью | `data/generated/thumbs/` | может быть пустым; **каталог существует** после старта, очистки и записи |
| Основное превью чата | `media_assets.thumb_data` | не зависит от диска |

Состояние: `missing` → mkdir при старте (`ensure_media_directories`) и при `make_thumbnail`; prune generated **не** переводит в `missing`.

## Ход беседы (busy)

Существующая сущность `ConnectionManager` (одна активная задача на `conversation_id`).

| Состояние | UI | Сервер |
|-----------|-----|--------|
| idle | отправка разрешена | `is_busy=False` |
| sending (клиент) | composer заблокирован (`_sendInFlight` / предзагрузка) | ход на сервере ещё может не начаться |
| running | composer заблокирован | `is_busy=True` до конца оркестратора (включая текст после PNG) |
| busy-reject | предупреждение, текст в поле, **running сохраняется** | вторая задача не стартует, WS `error` `code=busy` |

Переходы: `idle → sending` (клик «Отправить», синхронно); `sending → running` (принят `user_message`); `sending → idle` (отказ health/сокета/прогрева); `running → idle` (`done` / реальная ошибка хода / cancel); `running + второй user_message → running` (reject, без `idle`); `sending + второй клик → sending` (игнор на клиенте, без WS).

## Прогрев

Без новых сущностей. Маршруты — см. [contracts/ops-hygiene.md](./contracts/ops-hygiene.md).
