# Research: 009-agent-web-search

## 1. Провайдер поиска по умолчанию

**Decision**: Встроенный пакет **`ddgs`** (DuckDuckGo-style метапоиск без API-ключа). Вызов синхронного API в `asyncio.to_thread`, чтобы не блокировать event loop.

**Rationale**:
- Нулевой порог настройки на LAN-стенде (пустой `WEB_SEARCH_URL`).
- Нет секретов в `.env`.
- Соответствует конституции III (простота) и IV (in-process).

**Alternatives considered**:
| Вариант | Почему не выбран |
|---------|------------------|
| Обязательный SearXNG / `WEB_SEARCH_URL` only | Текущий 007-режим; блокирует UX без отдельного сервиса |
| SaaS (SerpAPI, Bing, Google CSE) | API-ключ, квота, лишняя зависимость для одного оператора |
| Self-hosted SearXNG как обязательный компонент | Микросервис / отдельный контейнер — запрет конституции III |
| `duckduckgo-search` (старое имя) | Пакет переименован/развивается как `ddgs`; берём актуальное имя из PyPI |

## 2. Override через WEB_SEARCH_URL

**Decision**: Если `(settings.web_search_url or "").strip()` непустой → **только** `GET base?q=query` (как сегодня). Иначе → ddgs. **Нет fallback** на ddgs при ошибке URL в том же вызове.

**Rationale**: Явный операторский override должен быть предсказуемым; молчаливый fallback маскирует поломку SearXNG.

**Alternatives considered**:
- Fallback URL→ddgs при 5xx — отвергнуто (непрозрачность).
- Параллельный вызов обоих — отвергнуто (шум, лишняя нагрузка).

## 3. Нормализация ответа

**Decision**: Единый контракт:

```json
{"status":"ok","query":"…","provider":"ddgs"|"url","results":[{"title":"…","url":"…","snippet":"…"}]}
```

Отказ: `status:"rejected"`, `error` ∈ `empty_query` | `timeout` | `provider_error` | `rate_limited` | `invalid_web_search_url`.

Код `web_search_unconfigured` **удаляется** из штатного пути (FR-008).

Для URL-override:
- JSON со списком → map в results;
- HTML/plain → один псевдо-result (`title` из страницы, `url` = request URL, `snippet` = текст) если список не разобрать.

**Rationale**: Модель и MCP видят один schema; проще тесты и промпты.

## 4. Матрица доступа

**Decision**:
- `PRESET_TOOL_NAMES["default"]` += `web_search`
- `web_role_tools()` **всегда** `("fetch_url", "web_search")`
- `general`, `image_gen`, `img2img`, `document_analysis` — без прямого `web_search`
- `general` ищет через `spawn_subagent(role="web")`

**Rationale**: Зафиксировано владельцем; не расползает tool по image-пресетам.

## 5. Конфиг и лимиты

**Decision**:
- `WEB_SEARCH_URL` — пусто = ddgs (документировать в `.env.example`)
- `WEB_SEARCH_MAX_RESULTS` / `settings.web_search_max_results` default **5**
- Timeout: существующий `_with_tool_timeout("web_search")` + httpx timeout для URL; для ddgs — тот же tool timeout + thread
- Anti-loop: существующий `MAX_SAME_TOOL_PER_TURN` достаточен

**Alternatives considered**: Отдельный `WEB_SEARCH_TIMEOUT` — избыточно для v1.

## 6. Промпты

**Decision**: Обновить `COORDINATOR_DELEGATION_SUFFIX` и `_WEB_PROMPT`: координатор `default` может сам вызвать `web_search` для простых фактов; многошаговый search→fetch — роль `web`. Эталон в `docs/Sys-prompt.md`; seed/migrate только если пресеты читают из БД текст, который нужно синхронизировать (проверить при implement).

## 7. Тесты

**Decision**:
- Mock `ddgs` / функция `_ddgs_search` — unit без сети
- Mock httpx для URL override
- Заменить `test_web_search_unconfigured_rejected` на «пустой URL → ddgs path»
- `web_role_tools` всегда содержит `web_search`
- `PRESET_TOOL_NAMES["default"]` содержит `web_search`; image/document — нет

## 8. Переопределение 007 FR-013

**Decision**: В 009 spec FR-008 явно снимает «без URL нельзя искать». Документы 007 (spec/contracts) **не** переписываем ретроактивно целиком; HANDBOOK §9.6 и AGENTS отражают новое поведение. При необходимости одна строка-указатель в 007 contracts — опционально в tasks docs.

---

Все пункты Technical Context закрыты; NEEDS CLARIFICATION не осталось.
