# Data model: 001-chat-and-ws

Сущности уже в `app/db/models.py`. Снимок полей, нужных чату.

## Preset

- `id`, `name`, `slug` (unique), `system_prompt`, `is_default`, `sort_order`, `created_at`
- Ровно один `is_default=true` ожидается бизнес-логикой seed

## Conversation

- `id`, `title`, `preset_id`, `owner_user_id`, `created_at`, `updated_at`
- `deleted_at` — мягкое удаление (корзина)
- `composer_draft_text` — черновик composer (в т.ч. from-image), очищается после send

## Message

- `id`, `conversation_id`, `role` (`user` / `assistant` / `tool` / system as in enum)
- `content_text` — плоский текст
- `content_json` — структура: images, image_asset_ids, tool_calls, parts
- Инвариант: в `content_text` ассистента нет markdown `![](url)`

## PromptMacro

- alias, тело, категория, режимы selected / full / semantic (см. модель и UI `/macros`)

## Состояния хода (не отдельная таблица целиком)

- Черновик assistant в БД + `generation_state` для WS `connected` / `generation_update`
