# Data Model: 012-hidden-turn-cancel

Новых сущностей БД, полей `content_json` и HTTP/WS-контрактов нет.

Клиентские флаги (уже частично существуют; 012 добавляет эпоху и «ждём ack»):

| Имя | Смысл | Изменение 012 |
|-----|--------|----------------|
| `_pendingSendAttempt` | текст/вложения неотправленной реплики для отката при `busy` | удерживает UI от silent complete |
| `[data-pending-send]` | пузырь user без `message_id` | не удалять при force `loadMessages` |
| `_awaitingGenerationAck` | оптимистичный стрим без серверного `ack` | не complete по `in_progress: false` |
| `_generationSyncEpoch` | поколение текущей отправки | игнорировать status-fetch, начатый раньше |

Сервер: `JobCancelled` (очередь тяжёлых jobs) транслируется в существующий `TurnCancelled` (ход).
