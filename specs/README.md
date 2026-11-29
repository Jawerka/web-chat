# Реестр фич SDD — web-chat

Один канон. Номер в имени каталога (`NNN`) обязан совпадать с этой таблицей.
Активная фича: `.specify/feature.json` (не коммитить). Конституция: `specs/memory/constitution.md`.
Операционка цикла: `.specify/memory/next-steps.md`. Slash в Cursor: `/speckit-specify` (дефис).

Изменение поведения продукта: сначала spec (и plan/tasks при необходимости), затем код.
Снимки 000–004 описывают **фактическое** поведение стенда; код в них не пилим.

| # | Каталог | Зависимости | Когда начинать | Статус |
|---|---------|-------------|----------------|--------|
| 000 | `000-sdd-bootstrap` | constitution | сразу после пост-установки SDD | закрыта |
| 001 | `001-chat-and-ws` | 000 | после quickstart 000 | закрыта |
| 002 | `002-agent-and-tools` | 001 | после quickstart 001 | закрыта |
| 003 | `003-media-and-sd` | 002 | после quickstart 002 | закрыта |
| 004 | `004-auth-and-ops` | 003 | после quickstart 003 | закрыта |
| 005 | `005-forge-neo-webui` | 003, 004 | после закрытия 004 | закрыта |
| 006 | `006-ops-hygiene` | 005 | после закрытия 005 | закрыта |
| 007 | `007-llm-subagents` | 002, 003 | после закрытия 006 | закрыта |
| 008 | `008-subagent-ui-visibility` | 007 | после закрытия 007 | закрыта |
| 009 | `009-agent-web-search` | 007, 008 | после закрытия 008 | закрыта |
| 010 | `010-web-search-grounding` | 009 | после закрытия 009 | закрыта |
| 011 | `011-stream-ui-stability` | 006, 008 | после закрытия 010 | implemented (waiting-рецидив) |
| 012 | `012-hidden-turn-cancel` | 001, 002, 011 | после закрытия 011 | implemented |
| 013 | `013-edit-send-regenerate` | 001, 006, 012 | после закрытия 012 | implemented |
| 014 | `014-regen-done-images` | 001, 003, 013 | после закрытия 013 | implemented |

После 004 новые фичи — изменения поверх baseline (не AUDIT-рефакторинг в этом списке).

## Домены снимков

- **000** — тулчейн Spec Kit, указатели в AGENTS/README, удаление одноразового гайда установки.
- **001** — чат UI, беседы REST, WebSocket turn/resume/F5, пресеты, composer, `@alias` UI.
- **002** — оркестратор, LLM, tools in-process, MCP `:8091`, RAG, анти-loop, черновик assistant.
- **003** — upload/generated, `/media/asset`, галереи, SD WebUI, img2img, sd-bridge, booru, WD14.
- **004** — auth/сессии, Postgres, health, retention, WireGuard, systemd, trusted internal.

## Новые фичи (поверх baseline)

- **005** — дополнительная поддержка Forge Neo на том же адресе генерации: эталонный рецепт anima/Qwen, прогрев/здоровье без ложных отказов, классический WebUI сохраняется.
- **006** — операционная гигиена после 005: дисковые превью без ERROR после очистки, реплика не теряется при busy, блокировка отправки до health/прогрева, прогрев с loopback без сессии.
- **007** — координатор беседы запускает субагентов (генерация, документы, сеть) и суб-суб агентов; в родительский контекст возвращается свёртка, артефакты остаются в текущей беседе.
- **008** — видимость субагентов в ленте: явный live-индикатор в пузыре текущего ответа и постоянная метка на сообщении ассистента после хода (снимок + сверка с учётом запусков); плюс верхний отступ у пузыря пользователя и waiting-пузыря ассистента.
- **009** — встроенный `web_search` без API-ключа (ddgs по умолчанию), опциональный `WEB_SEARCH_URL`; tool у пресета `default` и роли `web`; честный отказ без выдуманных результатов (переопределение 007 FR-013).
- **010** — grounding web search: нумерованные hits, cite-or-abstain, `content_json.web_sources` + UI «Источники из сети», fold hits субагента `web`, anti-loop web tools; матрица tools без расширения.
- **011** — стабильный пузырь стрима с размышлениями (без прыжков waiting/ширины), стабильный зазор до реплики оператора, автоскрытие info-баннера прогрева SD.
- **012** — не закрывать оптимистичный стрим по устаревшему `generation-status`; reconnect-sync только после `connected`; отмена SD завершает ход, а не «успешный» tool.
- **013** — правка user-реплики + Send: PATCH и перегенерация в одном жесте; lock отправки не глотает вложенный regenerate; явный журнал при пропуске.
- **014** — после завершения regenerate изображения видны в ленте без F5; тот же исход для кнопки и Edit+Send.

- **015-session-access** — [spec](015-session-access/spec.md): F01/F02, roadmap T010–T012; закрыта: tasks и приёмка выполнены 2026-10-16; выпущена на сервер.

- **016-durable-turn-results** — [spec](016-durable-turn-results/spec.md): F03/F15: исходники после commit, durable ack/done, fault matrix; roadmap T013–T015; закрыта и выпущена 2026-10-16.

- **017-heavy-queue-lifecycle** — [spec](017-heavy-queue-lifecycle/spec.md): F04: живучесть workers, bounded shutdown и честный health; roadmap T016–T018; закрыта и выпущена 2026-10-16.

- **018-cancel-owned-awaits** — [spec](018-cancel-owned-awaits/spec.md): F05/F08: отмена stream и cleanup задач/слотов субагентов; roadmap T019–T021; закрыта и выпущена 2026-10-16.

- **019-delegation-tool-contract** — [spec](019-delegation-tool-contract/spec.md): F09/F10: наследование модели, allowlist и строгий ввод tools; roadmap T022–T024; закрыта и выпущена 2026-10-21.

- **020-delegation-provenance** — [spec](020-delegation-provenance/spec.md): F11/roadmap T025–T027; перенос artifacts и citations через вложенные folds, устойчивые source_id, согласованные web_sources и явная неполнота. закрыта и выпущена 2026-10-22; C09 пройдена, 48 targeted tests passed, health ok.

- **021-subagent-tree-scheduling** — [spec](021-subagent-tree-scheduling/spec.md): F12/roadmap T028–T030; раздельные live/compute limits, передача permit при ожидании потомка, общий run/tool/deadline budget, частичные результаты; закрыта и выпущена 2026-10-22; C10 пройдена, 36 tree tests + 1 отдельный SD test passed, health ok.

- **022-subagent-turn-recovery** — [spec](022-subagent-turn-recovery/spec.md): F20/roadmap T031–T033; process identity, idempotent orphan recovery, active-turn live filters; закрыта и выпущена 2026-10-22; C11 пройдена, 50 combined tests passed, PostgreSQL migration/data-preservation verified, health ok.

- **023-turn-draft-durability** — [spec](023-turn-draft-durability/spec.md): F14/F15; reasoning persistence, send idempotency/retry, per-tab attachment ownership; C12 browser acceptance passed in isolated staging and the package was released 2026-10-22.


## Выпуск 2026-10-22

Пакеты 023–030 и задачи T001–T054 прошли приёмку и контролируемый выпуск 2026-10-22. Финальный изолированный набор: 816 passed, 2 skipped, 7 deselected; production PostgreSQL migration, C12 staging browser acceptance, полный backup/rollback и post-restart health/MCP smoke test подтверждены. Подробности и ограничение model_matches=false см. docs/audit-progress.md. Незакоммиченные изменения сохранены.

- **028-subagent-panel-control** — [spec](028-subagent-panel-control/spec.md): T046–T048; дерево субагентов, выборочная отмена ветки, явный retry. закрыта и выпущена 2026-10-22: implementation, tests and package acceptance passed; release record in docs/audit-progress.md.

- **029-subagent-vision-eval** — [spec](029-subagent-vision-eval/spec.md): T049–T051; scoped image vision, truthful Russian SD summary, mock evaluation. закрыта и выпущена 2026-10-22: implementation, tests and package acceptance passed; release record in docs/audit-progress.md.

- **030-docs-media-context** — [spec](030-docs-media-context/spec.md): T052–T054; DOCX tables, cursor cleanup, token budget. закрыта и выпущена 2026-10-22: implementation, tests and package acceptance passed; release record in docs/audit-progress.md.

- **031-subagent-permission** — spec/031-subagent-permission/spec.md: прежний чекбокс разрешения субагентов; superseded удалением в 032 до незавершённой браузерной приёмки T020. Production migration/restart d4e5f6a7b8c9 произошли до этого удаления.


- **032-remove-subagents** — spec/032-remove-subagents/spec.md: полное удаление subagent runtime/API/MCP/UI; отдельные web_search и document tools остаются; старые строки запусков архивируются. Runtime/API/MCP/UI removal deployed 2026-11-25; archive contains 4 prior runs; isolated browser/SQLite/PostgreSQL acceptance passed 2026-11-26 (mock LLM/search, no production auth changes).

- **033-maintenance-alignment** — сопровождение, выравнивание модели/зависимостей и выделение regenerate; принята и выпущена 2026-11-26; доказательства в tasks.md.

- **034-image-generation-ux** — [spec](034-image-generation-ux/spec.md): активное превью вверху, очистка старого кадра, номера результатов, переход к генерации и предложение img2img; приёмка в tasks.md.

- **035-project-audit-usability** — [spec](035-project-audit-usability/spec.md): ревизия2026-11-28, Anima/Qwen и выбор checkpoint, доступ к документам, лимиты загрузки, навигация настроек и фильтры галерей; выпуск/ограничения в tasks.md и docs/AUDIT-2026-11-28.md.

- **036-alias-sd-sync** — [приёмка](036-alias-sd-sync/acceptance.md): восстановление URL импорта в Forge Neo, объединение каталогов без потери SD-only aliases, совместимость autocomplete и always-on раскрытия; выпущена2026-11-28.

- **037-security-durability** — [спецификация](037-security-durability/spec.md): повторная ревизия authz, сетевых границ, MCP и сохранности uploads; реализация начата, live deployment ожидает доступности CT107.

- **038-image-generation-correctness-ux** — спецификация и задачи SD correctness/UX; реализация локальная, pytest и live-приёмка открыты.

- **039-chat-ux** — [спецификация](039-chat-ux/spec.md): переключатель режимов, Markdown, undo, доступность и мобильная навигация; реализация начата.

- **040-visual-system** — [спецификация](040-visual-system/spec.md): контрастные токены, reduced motion и тема light/dark/system; реализация локальная, browser QA открыт.

- **041-operations-durability** — [спецификация](041-operations-durability/spec.md): очередь, DNS, backup/restore, CI и лимиты документов; реализация начата.

- **042-chat-ux-logging-hotfix** — [спецификация](042-chat-ux-logging-hotfix/spec.md): DB-asset attach, INFO-логи после запуска MCP, параметры lightbox, фон заголовков, адаптивная панель режимов и актуальное переключение тем; выпуск и браузерная приёмка в `tasks.md`.

- **043-chat-generation-ux** — [спецификация](043-chat-generation-ux/spec.md): устойчивое создание беседы, компактная панель режимов, единый reasoning-блок и сохранение live-превью между кадрами; бюджет 10 изображений за ход наследуется из текущего `main`.
