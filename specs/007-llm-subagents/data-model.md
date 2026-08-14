# Data model: 007-llm-subagents

## SubagentRun

Учётный запуск субагента или специалиста в рамках хода беседы.

| Поле | Тип | Правила |
|------|-----|---------|
| `id` | UUID PK | |
| `conversation_id` | UUID FK → conversations ON DELETE CASCADE | та же беседа оператора |
| `source_user_message_id` | UUID FK → messages | ход, в котором запущен |
| `parent_run_id` | UUID FK → subagent_runs NULL | NULL у прямого потомка координатора |
| `depth` | int | 1 или 2; 0 не храним (координатор — не run) |
| `role` | enum string | `image` \| `document` \| `web` \| `general` |
| `status` | enum string | `queued` \| `running` \| `succeeded` \| `failed` \| `cancelled` \| `rejected` |
| `task` | text | поручение координатора (усечь при записи до 8000) |
| `brief` | text NULL | опциональный контекст, ≤ 2000 |
| `result_summary` | text NULL | свёртка для родителя |
| `result_json` | JSON NULL | `{status, summary, artifacts, quotes, truncated}` |
| `trace_json` | JSON NULL | внутренний след (раунды, имена tools, усечённые аргументы); **не** в LLM родителя |
| `error_message` | text NULL | причина fail/reject |
| `started_at` / `finished_at` | timestamptz | |
| `created_at` | timestamptz | |

Индексы: `(conversation_id, source_user_message_id)`, `(parent_run_id)`, `(status)` где status in_progress для F5.

### Переходы status

```text
queued → running → succeeded
                 → failed
                 → cancelled
queued → rejected   # глубина, лимит слотов, невалидная роль
running → cancelled # отмена хода
```

Неизменяемо после `succeeded|failed|cancelled|rejected`, кроме заполнения `finished_at` / свёртки в том же коммите завершения.

## SubagentResult (не таблица)

Контракт свёртки, кладётся в `result_json` и в tool-message координатора:

- `status`: `succeeded` \| `failed` \| `cancelled` \| `rejected`
- `summary`: string ≤ 4096 вместе со всем JSON
- `artifacts[]`: `{kind: image|document|url, url?, asset_id?, attachment_id?}`
- `quotes[]`: до 3 строк ≤ 400 символов
- `truncated`: bool
- `run_id`: UUID
- `role`, `depth`

## RoleProfile (код, не БД)

- `name`, `system_prompt`, `tool_names[]`, `may_spawn: bool`

Не плодить строки в `presets`.

## TurnContext (расширение)

Новые поля (не колонки БД):

- `subagent_depth: int = 0`
- `subagent_run_id: UUID | None`
- `subagent_slot: asyncio.Semaphore` — общий на дерево хода
- `tool_state` — **общий** anti-loop хода (уже есть)

## Message / Conversation

Схема не меняется. Tool-сообщения координатора содержат только JSON свёртки `spawn_subagent`. Worker не пишет `messages` в ленту.

`AssistantStreamDraft.content_json` может держать `active_subagents: [{id, role, status, title}]` для F5 вместе с `phase` / `active_tool`.

## search_conversation_documents / fetch_url

Новых сущностей нет: RAG `DocumentChunk` и `Attachment` как в 002/003. `fetch_url` не кэширует страницы в БД в v1 (текст только в trace/свёртке worker'а).

## Инварианты

- `depth == 1` ⇒ `parent_run_id IS NULL`
- `depth == 2` ⇒ `parent_run_id` указывает на run с `depth == 1`
- `depth > 2` не вставляется
- `conversation_id` run = `conversation_id` source message
- Вложения, на которые ссылается task, принадлежат той же беседе
- `trace_json` не передаётся в `history_to_llm_messages`
