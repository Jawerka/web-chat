# Contract: live-бейдж субагента

JSON-ключи английские. Пояснения русские.

Кадры канала **те же**, что в закрытом 007: [ws-subagent.md](../../007-llm-subagents/contracts/ws-subagent.md). Этот файл **не заменяет** и **не правит** 007. Уточняется только отображение в пузыре текущего ответа.

## Кадры (без новых type)

Клиент по-прежнему обрабатывает:

- `subagent_start` — `{type, id, parent_id, role, depth, title}`
- `subagent_progress` — `{type, id, stage, detail}`
- `subagent_done` — `{type, id, status, summary}`
- `progress.subagents[]` — компактный снимок живых
- `connected.subagents[]` при `in_progress` — F5

Новый WS-тип для метки **не** вводится.

## Live-индикатор (008)

Пока run жив, в пузыре **текущего** ответа ассистента (тот же `.message-subagents`, не новый пузырь) MUST быть явный индикатор:

- роль;
- краткий `title` или `stage`/`detail`;
- статус «идёт» для `queued`/`running`.

Индикатор MUST быть заметнее приглушённого служебного текста (не только `color: muted`). Несколько run — отдельные `<li>`, не одна анонимная пометка.

После `subagent_done`, пока ход ещё открыт: элемент этого `id` MUST обновить `status` (`succeeded` | `failed` | `cancelled` | `rejected`) и MUST NOT оставаться в виде «идёт».

Без кадра с реальным `id` (нет run) клиент MUST NOT показать индикатор, даже если в токене ассистента есть слова про субагента.

## F5

Как 007: `connected.in_progress` + `subagents` / черновик `content_json.active_subagents`. 008: если в черновике уже есть `content_json.subagents` (завершённые этого хода), их тоже показать в том же компактном списке рядом с живыми.

## Запреты (007 FR-014)

MUST NOT:

- отдельные пузыри реплик исполнителя;
- полный внутренний след worker в ленте;
- markdown-картинки в тексте; изображения по-прежнему `type=image` + `content_json.images`.
