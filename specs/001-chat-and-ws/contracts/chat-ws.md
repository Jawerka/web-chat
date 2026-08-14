# Контракт UI чата и REST/WS (as-is)

Поля JSON — английские. Поведение — как в коде на 2026-08-14.

## Страницы

| Метод | Путь | Назначение |
|-------|------|------------|
| GET | `/` | Главный чат |
| GET | `/macros` | Редактор `@alias` |
| GET | `/login` | Вход (если auth) |

## REST бесед (префикс `/api/conversations`)

| Метод | Путь | Назначение |
|-------|------|------------|
| GET | `` | Список |
| POST | `` | Создать |
| GET | `/trash` | Корзина |
| DELETE | `/trash` | Очистить корзину |
| POST | `/{id}/restore` | Восстановить |
| DELETE | `/{id}/permanent` | Удалить навсегда |
| GET | `/{id}` | Деталь + история |
| PATCH | `/{id}` | Переименовать / поля |
| POST | `/{id}/generate-title` | Автозаголовок |
| GET | `/{id}/export` | Markdown |
| DELETE | `/{id}` | В корзину |
| GET | `/{id}/generation-status` | Статус хода |
| GET | `/{id}/llm-context` | Отладка контекста |
| POST | `/from-image` | Новая беседа с картинкой (см. 003) |

Также: `/api/presets`, `/api/prompt-macros`, `/api/search`, `/api/upload`, `/api/messages` под префиксом conversations.

## WebSocket `GET /ws/{conversation_id}`

Клиент → сервер: `user_message` (`text`, `attachment_ids`, опционально override `llm_base_url` / `sd_webui_url` / `model`), `cancel`, `regenerate` (`message_id`), `ping`.

Сервер → клиент (чат): `connected` (+ generation state), `ack`, `text_delta`, `reasoning_delta`, `tool_start`, `tool_done`, `image`, `progress`, `generation_update`, `error`, `done`, `pong`.

Системный канал `/ws/events`: `gallery_update`, `logs_append` (не путать с ходом беседы).

## UI-инварианты

- Картинки — сетка `.message-images`, не markdown в тексте.
- Resume: клиент читает `connected.in_progress` и продолжает слушать поток.
- История после F5 — REST, не память WS.
