# Data model: 004-auth-and-ops

## User

- `id`, `login`, `slug`, `display_name`, `role` (admin/user)
- password hash, `media_token` (AES-GCM gallery uploads)
- сессия — cookie, не строка в этой таблице обязательно (см. auth_service)

## Conversation.owner_user_id

- изоляция бесед при AUTH_ENABLED

## Health snapshot

- не таблица продукта; точки доступности каждые ~30 с за час в health_service

## Retention

- uploads / generated / trash дни из настроек; timer `web-chat-cleanup`
