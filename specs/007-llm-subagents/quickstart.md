# Quickstart: 007-llm-subagents

Приёмка после implement. Не ставить `WEB_CHAT_TEST_CLEANUP_LIVE`. LLM и SD не рестартить, пока гоняются изолированные pytest.

## Prerequisites

- Активная фича: `specs/007-llm-subagents`
- venv: `cd /root/web-chat && source .venv/bin/activate`
- Миграции: таблица `subagent_runs` есть (Postgres Alembic / SQLite migrate)

## Автотесты

```bash
cd /root/web-chat && source .venv/bin/activate
pytest -q tests/test_subagent_runner.py tests/test_subagent_fold.py tests/test_subagent_depth.py tests/test_spawn_subagent_tool.py tests/test_fetch_url_ssrf.py tests/test_subagent_ws.py tests/test_preset_tools.py
```

Ожидание: зелёный прогон, без живого `:7860` / внешнего веба (моки LLM и HTTP).

## Сценарии приёмки (спека)

1. **Простой вопрос** — координатор отвечает без строки в `subagent_runs`.
2. **Делегирование** — мок LLM координатора вызывает `spawn_subagent`; в истории родителя tool-result = свёртка ≤ 4096, без `trace_json`.
3. **Картинка** — image-worker возвращает artifact URL; WS `image` в той же беседе; текст ассистента без `![](`.
4. **Документ** — длинный extract у worker; координатор видит summary+quotes, не 50k сырого текста.
5. **Глубина 2** — general → document specialist; depth=3 rejected.
6. **Отмена** — `cancel_event` переводит живые run в `cancelled`.
7. **Параллель** — два spawn в одном раунде; один fail не затирает succeeded второго.
8. **Сеть** — `fetch_url` на `http://127.0.0.1/` rejected; публичный URL в тесте мокается.
9. **F5** — при running run `connected.subagents` непустой и `in_progress` true.
10. **UI** — компактный статус, нет пузырей внутреннего диалога worker.

## Ручной смоук (опционально, живой стенд)

```bash
./restart.sh status
# В UI: «нарисуй красный шар» в пресете генерации — картинка в ленте, статус субагента мелькает.
# «Прочитай вложение и кратко перескажи» — ответ по сути, в журнале есть subagent_runs.
```

После кода: только `./restart.sh` (не LLM/SD).

## Acceptance gate

- Все пункты 1–9 закрыты pytest (10 — ручной чеклист UI).
- Конституция: нет вызова собственного MCP из чата; нет base64 в LLM; слой `api/` не содержит цикл субагента.
