# Research: 001-chat-and-ws

## Решение: REST для истории, WS только для хода

- **Decision**: история грузится REST (`GET /api/conversations/{id}`); интерактивный turn — `WS /ws/{conversation_id}`.
- **Rationale**: так устроено сейчас (`pages` + `websocket.py`); F5 не зависит от живого сокета.
- **Alternatives considered**: хранить историю только в WS (отклонено фактом кода).

## Решение: connected несёт generation state

- **Decision**: после handshake сервер шлёт `connected` + поля `get_generation_state` (`in_progress`, phase, …).
- **Rationale**: resume после F5.
- **Alternatives considered**: клиентский localStorage как источник истины хода (есть черновик composer, но ход — серверный).

## Решение: пресеты фильтруют tools на стороне агента

- **Decision**: slug пресета задаёт набор tools (детали в 002); UI только выбирает пресет.
- **Rationale**: `tools_for_preset_slug` в интеграциях; чат не должен знать схемы tools.
- **Alternatives considered**: один набор tools на все беседы (legacy `None` ещё возвращает все definitions).
