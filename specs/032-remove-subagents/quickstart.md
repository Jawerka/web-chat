# Quickstart: удаление субагентов

Проверки выполняются на изолированных БД и тестовых клиентах.

1. Прогнать целевые pytest для удалённых tool/WS/API поверхностей и затронутых независимых инструментов.
2. Проверить Alembic/SQLite миграции: исходные строки запуска переходят в архив без изменения количества и содержимого; настройка беседы исчезает только из активного контракта.
3. Проверить MCP tool list: нет spawn_subagent и fetch_url; web_search, document tools и SD tools присутствуют.
4. Проверить обычный чат, regenerate, F5 recovery и document/web citations без subagent полей.
5. Открыть существующую беседу со старым content_json и убедиться, что история видна, а UI не показывает дерево.
6. После production backup и Alembic upgrade выполнить только ./restart.sh для web-chat и проверить /api/health, MCP и UI.

Не запускать pytest cleanup against production. Исторические rows не удалять.
