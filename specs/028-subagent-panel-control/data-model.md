# Модель данных

SubagentRun остаётся канонической строкой запуска.

| Поле | Статус | Правило |
|---|---|---|
| id, conversation_id, source_user_message_id, parent_run_id, depth, role, status, task, brief | существующие | Идентификатор и контекст дерева |
| model_name | новое nullable | Фактическая модель LLM; null у legacy/неизвестной |
| retry_of_run_id | новое nullable self-FK | Исходная failed-попытка |
| retry_input_json | новое nullable JSON | Frozen role/task/brief/model, attachment ids/URLs, allowed tool names; без base64/истории |

Состояния: queued → running → succeeded/failed/cancelled/rejected. Retry разрешён только для failed и вставляет новый run; исходный не меняется. Branch cancel переводит выбранный queued/running run и потомков в cancelled; независимые ветки не затрагиваются. Завершение при гонке cancel/finish идемпотентно.

Добавленные поля nullable; старые строки читаются. Удаление беседы продолжает каскадное удаление её runs. Repository lookup всегда ограничен conversation_id.
