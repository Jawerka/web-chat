# Исследование: удаление субагентов

## Решения

- **Полностью удалить доступные поверхности**: убрать spawn tool из chat/MCP, WS cancel/retry, composer toggle, дерево и REST-поля.
- **Сохранить самостоятельные инструменты**: web_search, document search и SD tools не зависят от делегирования и остаются.
- **Убрать worker-only fetch_url**: сейчас основной чат получает его только в роли web worker, а внешний MCP публикует тот же handler. Без субагентов нет существующего UI-пути для такого fetch; endpoint удаляется вместе с web specialist.
- **Сохранить данные без runtime ORM**: переименовать таблицу запусков в subagent_runs_archive. Не читать, менять или удалять строки из приложения.
- **Не очищать исторические спецификации**: они объясняют прежние решения, но не описывают текущий публичный продукт.
- **Старые беседы**: исключить subagents_enabled из модели/API и удалить PostgreSQL-колонку; старое содержимое сообщений сохраняется, но не сериализуется как живое дерево.

## Факты текущего кода

- spawn_subagent регистрируется в чатовом tool registry и MCP.
- WebSocket имеет отдельные cancel/retry команды; GenerationState и AssistantStreamDraft восстанавливают дерево после F5.
- subagent/folding.py содержит и worker-only свёртку, и общие helpers для document search и web citation persistence.
- subagent/web_fetch.py реализует и web_search_query, и fetch_url_page; web_search используется основной моделью.
- Подготовка regenerate использует history_builder.py и также передаёт subagents_enabled.
- SQLite старты выполняют отдельные ad-hoc миграции; архивирование таблицы должно быть идемпотентным.
