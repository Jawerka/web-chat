# Модель данных 015

Схема не меняется. User.id/is_active и подписанная сессия определяют RequestUser.
Conversation.owner_user_id определяет доступ к Message.conversation_id и его
Attachment. Удалённая/отсутствующая беседа недоступна по действующему сервису доступа.
ConnectionManager хранит subscriber_user_id для системного канала; None означает
публичный режим только без auth/изоляции. Состояние active_task определяет busy.
