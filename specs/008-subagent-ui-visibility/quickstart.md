# Quickstart: 008-subagent-ui-visibility

Приёмка после implement. Не ставить `WEB_CHAT_TEST_CLEANUP_LIVE`. LLM и SD на соседних хостах не вызывать в pytest и не рестартить.

Baseline 007 закрыт: таблица `subagent_runs`, WS `subagent_*`, компактный `.message-subagents`. Эта фича — метка в истории, заметный live, CSS-зазор.

## Prerequisites

- Активная фича: `specs/008-subagent-ui-visibility`
- venv: `cd /root/web-chat && source .venv/bin/activate`
- Контракты: [history-subagents.md](./contracts/history-subagents.md), [live-badge.md](./contracts/live-badge.md), [data-model.md](./data-model.md)

## Автотесты

Изоляция HANDBOOK §14.4: временный SQLite, заголовки бесед `[pytest]`, моки LLM/HTTP. Живой `:8989` / `:7860` не нужен.

```bash
cd /root/web-chat && source .venv/bin/activate
pytest -q tests/test_subagent_history.py tests/test_subagent_ui_persist.py tests/test_subagent_ws.py tests/test_subagent_ui_css.py
```

Имена файлов уточнит `/speckit-tasks`; минимум покрытия:

1. **Persist** — после `subagent_done` / finalize черновика в `content_json.subagents` есть элемент с реальным `id` (= `subagent_runs.id`); `active_subagents` пуст. Ход без insert в `subagent_runs` — ключа нет или `[]`.
2. **API enrich** — `GET /api/conversations/{id}/messages`:
   - учёта нет, снимок пишет `succeeded` → в ответе метки нет;
   - учёт есть, снимок пуст → метка из БД;
   - учёт `failed`/`cancelled`, снимок `succeeded` → в ответе статус учёта.
3. **Контракт payload** — элемент метки: `id`, `role`, `status` из enum; без `trace_json`.
4. Регрессия 007: `tests/test_subagent_ws.py` (F5 `active_subagents` / `connected.subagents`) остаётся зелёной.

Ожидание: зелёный прогон без сети к LLM/SD.

## Приёмка LAN-оператора (UI)

После кода: `./restart.sh` (только web-chat).

1. **Live** — ход с реальным субагентом (или мок-ход на стенде, если оркестратор не дергать): в пузыре текущего ответа явный индикатор (роль + «идёт»), не мелкий muted-текст. Нет пузырей исполнителя.
2. **Done при открытом ходе** — индикатор этого run больше не «идёт».
3. **История** — завершить ход: постоянная метка остаётся на том же assistant **сразу** (без F5); после обновления страницы — тоже. Клик по метке с `summary` раскрывает свёртку результата (не полный `trace_json`).
4. **Ложные слова** — ход без spawn; в тексте «запустил субагента» — ни live, ни метки.
5. **Неуспех** — failed/cancelled/rejected виден как такой статус, не как успех и не как «запуска не было».
6. **CSS** — светлая и тёмная тема: у `.chat-message.user` и waiting-пузыря (`.streaming.waiting.is-busy` / `.streaming.is-busy` без контента) виден верхний зазор к предыдущему элементу и к шапке. Ширина waiting (`fit-content`) и размер live-превью SD (`.has-live-preview`) визуально те же. Gap всей ленты `.chat-messages` не раздут.

Превью SD для пункта 6 — если генерация уже идёт на стенде; иначе достаточно waiting без превью + проверка, что правила `.has-live-preview` в CSS не перетёрты.

## Acceptance gate

- Pytest persist + enrich + контракт зелёные; 007 WS-тесты зелёные.
- Пункты 1–6 чеклиста UI закрыты оператором.
- Конституция: нет вызова MCP из чата; нет base64 в LLM; `api/` без LLM-цикла; оркестратор не сплитован ради AUDIT.
