# Контракт после удаления

- REST conversation schemas не принимают/не возвращают subagents_enabled; неизвестное поле старого клиента игнорируется и не изменяет состояние.
- WebSocket не поддерживает subagent_cancel, subagent_retry и события дерева. Старые control messages получают стандартный unsupported_message_type; побочные эффекты отсутствуют.
- MCP tools list не содержит spawn_subagent или fetch_url; существующие document, web_search и SD tools остаются.
- GET messages / generation status не публикует дерево или active_subagents. Старые ключи из сохранённых JSON-сообщений фильтруются на выдаче.
- Таблица subagent_runs_archive доступна только как архив БД и не имеет приложения-клиента.
