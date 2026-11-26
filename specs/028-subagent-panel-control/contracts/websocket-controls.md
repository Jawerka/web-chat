# Контракт WebSocket: subagent controls

Сообщения идут в существующем authenticated socket конкретной беседы.

## Отмена одной ветки
Клиент отправляет {"type":"subagent_cancel","run_id":"<uuid>"}.
Сервер сверяет владельца через socket conversation и принадлежность run. Он отменяет выбранный run и потомков, сообщает subagent_done status=cancelled; соседние ветви не меняются.

## Повтор failed run
Клиент отправляет {"type":"subagent_retry","run_id":"<uuid>"}.
Допускается только failed run в этой беседе. Сервер создаёт один новый id, задаёт retry_of_run_id, восстанавливает snapshot параметров и повторно проверяет role/depth/budget. Клиент получает subagent_start/progress/done с новым id. Оригинал остаётся.

## Публичное дерево
Добавить parent_id, model, elapsed_sec и retry_of в существующие items, если значения доступны. Legacy run может не иметь model. Не отдавать trace_json, base64 или полную историю.
