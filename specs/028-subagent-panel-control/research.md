# Исследование: управление деревом субагентов

## Решения

- Использовать существующие subagent_runs и snapshots как источник дерева: snapshot.py уже разделяет терминальные и живые runs; отдельное хранилище UI создаст второй источник истины.
- Сохранять actual model при создании запуска: модель передаётся в SubagentRunner.run, но сейчас не сохраняется и не восстанавливается после F5.
- Cancel адресовать по run id и каскадировать только потомков: текущий cancel_turn отменяет весь ход.
- Explicit retry создаёт новую строку с retry_of_run_id и замороженными параметрами dispatch; оригинал не переписывается, повтор побочных действий не автоматический.

## Найденные факты

- WebSocket проверяет пользователя и доступ к беседе до соединения; все control messages остаются в этом scope.
- SubagentRun уже содержит conversation_id, source_user_message_id, process_instance_id, parent_run_id, depth, role, status, task, brief, result_summary/result_json, trace_json, error_message и времена.
- Public item содержит id, role, status, title, depth и опциональные stage/detail/summary; модель, parent id и elapsed time отсутствуют.
- Runner принимает llm_model/cancel_event, создаёт queued run и отменяет descendants при отмене родителя; активного registry отдельных run ids нет.
- Alembic является штатным механизмом изменения PostgreSQL schema; тесты идут на изолированных SQLite/PostgreSQL.
- UI уже отображает terminal subagent items и восстанавливает их рядом с assistant message.

## Ограничения

- Без отдельного сервиса, брокера и процесса.
- Не показывать trace_json, base64 и полный brief в обычной ленте.
- Повтор внешнего действия только после явного действия оператора.
