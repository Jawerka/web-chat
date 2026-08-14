# Quickstart: 010-web-search-grounding

Проверка grounding web search на стенде web-chat. Не рестартовать LLM/SD.

## Prerequisites

- Активная фича: `specs/010-web-search-grounding`
- venv: `source /root/web-chat/.venv/bin/activate`
- Сервис: `./restart.sh` после кода; `curl -sf http://127.0.0.1:8090/api/health`

## Автопроверки

```bash
cd /root/web-chat && source .venv/bin/activate
pytest -q tests/test_web_search.py tests/test_preset_tools.py \
  tests/test_conversation_tool_state.py \
  $(ls tests/test_web_sources*.py tests/test_subagent_fold*.py 2>/dev/null)
ruff check app/services/agent/subagent/web_fetch.py \
  app/services/conversation_tool_state.py \
  app/services/agent/tool_call_handler.py \
  app/services/agent/message_persister.py \
  static/js/chat-message-blocks.js
```

Ожидание: все тесты зелёные; ruff без ошибок на touched paths.

## Acceptance (ручной / полуавтомат)

1. **Нумерация**: mock или live `web_search` → в payload есть `results[].id` 1…N и непустой `results_text` с `[1]`.
2. **Cite-or-abstain**: в `docs/Sys-prompt.md` / пресете default есть правило отвечать из results и цитировать `[n]`.
3. **web_sources**: ход с поиском → у assistant в API/БД `content_json.web_sources` с URL из hits; URL только из текста модели без tool — **не** попадают в реестр.
4. **UI live**: во время поиска видна подпись «Поиск в интернете…».
5. **UI block**: после ответа — «Источники из сети» со ссылками.
6. **Fold**: субагент `web` с search → родительский fold/sources содержат url hits (не пусто при непустых results).
7. **Anti-loop**: 4-й `web_search` в одном ходе блокируется.
8. **Матрица**: `default` без `fetch_url`; нет auto-fetch всех hits.
9. **Health**: `./restart.sh status` — web-chat ok (LLM/SD не трогать).

## Contracts

- [web-search-result.json](./contracts/web-search-result.json)
- [web-sources.json](./contracts/web-sources.json)
- [web-sources.md](./contracts/web-sources.md)
