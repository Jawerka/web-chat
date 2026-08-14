# Quickstart: 009-agent-web-search

Проверка приёмки встроенного `web_search` на стенде web-chat.

## Предпосылки

- Корень: `/root/web-chat`, venv `.venv`
- Фича реализована (tasks `[X]`), зависимости установлены (`ddgs` в venv)
- `WEB_SEARCH_URL` пуст в runtime (default ddgs) — для сценариев A–C
- Не трогать LLM/SD хосты

## A. Unit / contract (без живого интернета)

```bash
cd /root/web-chat && source .venv/bin/activate
pytest -q tests/test_web_search.py tests/test_fetch_url_ssrf.py tests/test_preset_tools.py
ruff check app/services/agent/subagent/web_fetch.py app/services/agent/subagent/roles.py \
  app/integrations/tool_definitions.py app/integrations/tools/handlers.py app/config.py
```

**Ожидание**: все тесты зелёные; ruff без ошибок на указанных путях.

Проверяемые инварианты (см. [contracts/web-search.md](./contracts/web-search.md)):

- пустой `WEB_SEARCH_URL` → mock ddgs → `status=ok`, `provider=ddgs`, `results[]`
- заданный URL → mock HTTP → `provider=url`, ddgs не вызывался
- пустой query → `rejected` / `empty_query`
- `PRESET_TOOL_NAMES["default"]` содержит `web_search`
- `web_role_tools()` всегда содержит `web_search`
- image/document пресеты и роль `general` — без прямого `web_search`

## B. Restart + health

```bash
cd /root/web-chat
./restart.sh
curl -sf http://127.0.0.1:8090/api/health | jq -e '.status == "ok"'
```

**Ожидание**: сервис поднят; health ok (LLM/SD — как были, не чиним в рамках 009).

## C. Ручной smoke (опционально, с сетью)

С пустым `WEB_SEARCH_URL`, пресет `default`:

1. В UI: «Найди краткую справку: что такое WireGuard (1–2 предложения со ссылкой)».
2. В журнале/tool trace: вызов `web_search`, payload с `provider=ddgs` и невыдуманными URL.
3. Либо: `spawn_subagent` с `role=web` на многошаговый search→fetch — роль имеет `web_search`.

**Ожидание**: нет отказа `web_search_unconfigured`; нет сфабрикованных URL в tool JSON.

## D. Override smoke (опционально)

Временно задать `WEB_SEARCH_URL` на тестовый echo/SearXNG, `./restart.sh`, один запрос — в payload `provider=url`. Вернуть пустой URL после проверки.

## Acceptance checklist

- [x] pytest A зелёный
- [x] ruff на touched paths чистый
- [x] `./restart.sh` + `/api/health` ok
- [x] Контракт results соответствует [web-search-result.json](./contracts/web-search-result.json)
- [x] Документация HANDBOOK §9.6 отражает ddgs default

## Следующий этап после green acceptance

Фича 009 закрыта; следующая — по запросу владельца / `specs/README.md`.
