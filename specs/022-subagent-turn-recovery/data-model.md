# Модель данных: Восстановление запусков субагентов

## SubagentRun

- `source_user_message_id`: существующий turn identity; не меняется.
- `process_instance_id`: nullable UUID, UUID текущего процесса для новых записей; null означает legacy row.
- `status`: существующие queued/running и terminal статусы.
- `result_json`, `trace_json`: сохраняются при recovery; если result JSON уже содержит частичный результат, его completeness дополняется partial и warning `process_restarted`.
- `error_message`: получает `process_restarted` для orphan.
- `finished_at`: момент recovery для orphan.

Индекс process/status помогает startup scan; действующий conversation/source индекс остаётся.

## ActiveTurnState

In-memory поле на conversation session manager:

- `conversation_id`
- `source_user_message_id`
- создаётся при WS ack сообщения хода;
- очищается вместе с завершением background task.

## Recovery transition

| До | Условие | После | Побочные эффекты |
|---|---|---|---|
| queued/running | process id null или != current | failed | error `process_restarted`, finished_at, сохранить evidence |
| queued/running | process id == current | без изменения | активная текущая работа сохраняется |
| terminal | любое | без изменения | полностью идемпотентно |

## Инварианты

- Ни один старый queued/running не остаётся live после успешного recovery.
- Recovery не запускает LLM, SD или tools.
- Один source user message связывает всю вложенную ветвь с ходом.
- Live snapshot содержит только `conversation_id`, active source user message и current process id.
- Terminal history доступна независимо от process instance.
