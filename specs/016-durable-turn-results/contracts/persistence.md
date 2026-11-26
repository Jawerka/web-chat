# Контракты сохранения



- MediaService.ingest_sd_output_files и MediaRegistry.register_from_generated_file

  возвращают прежние URL/id; flush не удаляет исходник. После outer commit файл

  и thumbs удаляются, после rollback/close остаются. Ошибка unlink — warning.

- Подпись stat фиксируется до чтения; если файл позже заменён, cleanup его сохраняет.

- WS ack содержит прежний user_message_id, но только после commit.

- WS done содержит прежний assistant_message_id, но только после commit.

- При commit exception ack/done для соответствующей записи не отправляется;

  текущий механизм error/recovery остаётся ответственным за сообщение об ошибке.

- Send, Regenerate и overflow используют одни гарантии. Autotitle запускается

  после durable done в собственной сессии. API/JSON-поля и схема БД не меняются.
