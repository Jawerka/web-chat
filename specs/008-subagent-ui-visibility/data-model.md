# Data model: 008-subagent-ui-visibility

Новая таблица БД **не нужна**. Канон учёта — `subagent_runs` фичи 007 ([data-model](../007-llm-subagents/data-model.md)). Миграция Alembic / новая колонка — не требуются.

Схема `messages` не меняется: снимок живёт в существующем JSON `content_json`.

## SubagentRun (канон, без изменений схемы)

Поля 007: `id`, `conversation_id`, `source_user_message_id`, `parent_run_id`, `depth`, `role`, `status`, `task`, `brief`, `result_summary`, `result_json`, `trace_json`, `error_message`, timestamps.

Для метки UI из учёта берутся только: `id`, `role`, `status`, `result_summary` (как `summary`), `depth`. `title` — как в 007 `title_for_role(role)` либо уже сохранённый в снимке, если не пустой. `trace_json` / полный `task` в ленту и в снимок **не** попадают.

Статусы: `queued` | `running` | `succeeded` | `failed` | `cancelled` | `rejected`.

Терминальные: `succeeded` | `failed` | `cancelled` | `rejected`. Живые: `queued` | `running`.

Координатор depth=0 **не** строка таблицы — метки «координатор» нет.

## Снимок в `messages.content_json`

На сообщении **ассистента** (черновик и сохранённый ход).

| Ключ | Когда | Содержимое |
|------|--------|------------|
| `active_subagents` | ход открыт, есть живые run | кэш live / F5 (007) |
| `subagents` | после `done` / finalize | кэш постоянной метки |

Оба массива: элементы с английскими ключами. Запись только при реальном `id` (= `subagent_runs.id`). Ключ `run_id` в JSON элемента **не** вводить.

### Элемент `active_subagents[]` (live, как 007 + статус)

```json
{
  "id": "11111111-1111-1111-1111-111111111111",
  "role": "image",
  "status": "running",
  "title": "Генерация изображения",
  "depth": 1,
  "stage": "tool",
  "detail": "generate_image"
}
```

`stage` / `detail` опциональны (из `subagent_progress`). `status`: `queued` | `running`.

### Элемент `subagents[]` (история)

```json
{
  "id": "11111111-1111-1111-1111-111111111111",
  "role": "image",
  "status": "succeeded",
  "title": "Генерация изображения",
  "summary": "Сгенерировано 1 изображение.",
  "depth": 1
}
```

| Поле | Обязательно | Правила |
|------|-------------|---------|
| `id` | да | UUID run, совпадает с `subagent_runs.id` |
| `role` | да | `image` \| `document` \| `web` \| `general` |
| `status` | да | терминальный статус учёта |
| `title` | нет | краткий заголовок; пустой → UI показывает роль |
| `summary` | нет | из `result_summary`; пустой → роль + статус |
| `depth` | нет | 1 или 2 |

Несколько запусков одного хода — отдельные элементы (порядок: `created_at` учёта). Depth=2 (специалист) в том же списке, без отдельного пузыря.

Сообщение без реальных run: ключ `subagents` отсутствует или `[]`; UI не рисует оболочку метки.

Текст `content_text` **не** источник метки.

## Привязка run → assistant message

Новой сущности нет.

```text
User message U          ← subagent_runs.source_user_message_id
  [tool messages координатора со свёрткой — не метка]
Assistant message A     ← черновик хода / первое assistant после U
                          до следующего user
```

- Persist: писать снимок в `content_json` черновика A (`AssistantStreamDraft`).
- История: сгруппировать run по `source_user_message_id`; для каждого A найти предшествующий user U в ленте; канон метки A = run с `source_user_message_id = U.id`.
- Окно: после U до следующего сообщения с `role=user`. Если assistant в окне нет (ход ещё не создал черновик) — метки на истории нет, live идёт через WS.

## Правила сверки (FR-009)

Вход: снимок `content_json.subagents` (кэш) + список `SubagentRun` хода (канон).

Выход для `MessageOut.content_json.subagents` (и для UI):

1. Нет ни одного run в учёте для U → **метки нет**. Снимок игнорируется, даже если утверждает `succeeded`.
2. Учёт непустой, снимок пуст/отсутствует → элементы из учёта (роль, статус, `result_summary` → `summary`, title по роли).
3. Есть и снимок, и учёт → объединение **по `id`**: множество id = id из учёта; `status` всегда из учёта; `title`/`summary` из снимка, если не пустые, иначе из учёта / `title_for_role`.
4. `status` снимка `succeeded`, учёта `failed`|`cancelled`|`rejected` → показать статус учёта.
5. Живые run при открытом ходе остаются в `active_subagents`; в `subagents` попадают только терминальные (плюс live-индикатор обновляет статус в пузыре, пока ход открыт).

GET истории применяет сверку к DTO; канон в `subagent_runs` не переписывается снимком.

## Состояния live → history

```text
queued ──► running ──► succeeded ──► элемент в subagents, active очищен
                 ├──► failed
                 ├──► cancelled
queued ──► rejected ──► элемент в subagents (не «запуска не было»)
```

| Фаза | `active_subagents` | `subagents` | UI |
|------|--------------------|-------------|-----|
| Старт run | добавить live | без этого id | явный индикатор «идёт» |
| Progress | обновить stage/detail | без изменения | тот же индикатор |
| Done, ход открыт | убрать id | добавить/обновить терминальный | индикатор не «идёт» |
| Finalize / F5 после конца | `[]` | полный список терминальных хода | постоянная метка |
| F5, run ещё жив | как 007 | уже завершённые этого хода | live + завершённые в том же списке |
| Нет run | пусто | пусто | нет индикатора и нет метки |

Отмена хода оператором: live → `cancelled`; после сохранения метка со статусом `cancelled`.

## Message / MessageOut

Поля DTO без изменений: `id`, `conversation_id`, `role`, `content_text`, `content_json`, `created_at`. Обогащённый `content_json.subagents` — часть выдачи истории.

LLM-история (`history_to_llm_messages`) **не** должна тащить `subagents` / `active_subagents` в контекст модели как отдельный контент; это UI-кэш, как `images` обслуживается отдельно. Не класть base64.

## Инварианты

- Нет строки `subagent_runs` ⇒ нет метки и нет live-элемента с этим фактом.
- Метка только на assistant, не на user.
- Worker по-прежнему не пишет `messages` в ленту.
- Пустой заголовок/резюме не скрывают роль и статус.
- Снимок не заменяет учёт.
