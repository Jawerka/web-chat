# Следующий этап — web-chat SDD

Канон цикла для агента. Конституция: `.specify/memory/constitution.md`.
Реестр фич: `specs/README.md`. Skills: `.cursor/skills/speckit-*/SKILL.md`.
Upstream CLI: [github/spec-kit](https://github.com/github/spec-kit) (у нас `cursor-agent`, `v0.16.3`).

## Формат секции

Каждая команда `/speckit-*` в финальном ответе пользователю заканчивается:

```markdown
## Следующий этап

- **Рекомендуется**: `/speckit-…` — почему именно сейчас
- **Альтернатива**: `/speckit-…` — если уместно (можно опустить)
- **Блокер**: что исправить, если продолжать рано (можно опустить)
```

Правила: одна главная рекомендация; не предлагай «на будущее»; уточняй по чеклистам, `[NEEDS CLARIFICATION]`, незакрытым tasks, CRITICAL из analyze.

## Карта цикла

```text
/speckit-constitution
        ↓
/speckit-specify → /speckit-clarify? → /speckit-plan → /speckit-tasks
        → /speckit-analyze? → /speckit-implement → quickstart
        → следующая фича из реестра (/speckit-specify)
```

Опционально до implement: `/speckit-checklist`, `/speckit-converge` (после хотя бы одного implement), `/speckit-taskstoissues` (без GitHub — не использовать).

Slash в Cursor: дефис (`invoke_separator: "-"`).

| Slash | Skill | Зачем |
|---|---|---|
| `/speckit-constitution` | `speckit-constitution` | Принципы проекта |
| `/speckit-specify` | `speckit-specify` | `spec.md` + чеклист requirements |
| `/speckit-clarify` | `speckit-clarify` | До 5 уточнений → обратно в spec |
| `/speckit-plan` | `speckit-plan` | `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md` |
| `/speckit-tasks` | `speckit-tasks` | Исполнимый `tasks.md` |
| `/speckit-analyze` | `speckit-analyze` | Read-only сверка spec↔plan↔tasks |
| `/speckit-implement` | `speckit-implement` | Выполнить tasks |
| `/speckit-checklist` | `speckit-checklist` | Доп. качественные чеклисты |
| `/speckit-converge` | `speckit-converge` | Append-only недостающих tasks |
| `/speckit-taskstoissues` | `speckit-taskstoissues` | Не применять на этом стенде (нет GitHub) |

## Таблица переходов

| Завершённая команда | По умолчанию | Блокер / условие |
|---|---|---|
| `/speckit-specify` | `/speckit-plan` | `/speckit-clarify`, если есть `[NEEDS CLARIFICATION]` или чеклист requirements не пройден |
| `/speckit-clarify` | `/speckit-plan` | Повтор clarify, если остались high-impact |
| `/speckit-plan` | `/speckit-tasks` | Clarify, если в plan остались unresolved NEEDS CLARIFICATION |
| `/speckit-tasks` | `/speckit-analyze` | Сразу implement, если analyze уже чистый (issues=0) |
| `/speckit-analyze` | `/speckit-implement` | Правки spec/plan/tasks при CRITICAL/HIGH, затем повтор analyze |
| `/speckit-checklist` | plan или implement — по фазе | Дозаполнить `FEATURE_DIR/checklists/` |
| `/speckit-implement` | см. ниже | — |
| `/speckit-converge` | `/speckit-implement`, если tasks добавлены | PR/quickstart, если gap=0 |
| `/speckit-constitution` | вернуться к текущей фиче: plan или analyze | — |

После implement:

| Состояние | Рекомендация |
|---|---|
| Все `[X]`, quickstart не прогнан | Прогнать `quickstart.md` § acceptance |
| Все `[X]`, quickstart OK | `/speckit-specify` **следующей** фичи из реестра |
| Остались открытые tasks | Продолжить `/speckit-implement` |
| Код отстаёт от spec/plan (после baseline) | `/speckit-converge`, затем implement |
| Чеклисты incomplete | Закрыть или явное «continue» от пользователя |

As-is снимки 000–004: implement = артефакты в `specs/` и governance. Расхождение с кодом чинится **спекой**, не патчем `app/`.

## Гейты

- **Specify quality.** После черновика spec — `checklists/requirements.md`. Провалы (кроме clarification) чини в spec, до 3 итераций. Максимум 3 `[NEEDS CLARIFICATION]`.
- **Plan constitution check.** Нарушение без justification = ERROR.
- **Analyze = read-only.** Конституционный конфликт = CRITICAL. Implement при открытом CRITICAL не начинай.
- **Implement + чеклисты.** Незакрытые `- [ ]` в `FEATURE_DIR/checklists/` — стоп, спросить пользователя.
- **Converge = append-only.** Только новая секция `## Phase N: Convergence` внизу `tasks.md`.
- **Clarify.** Не вызывать, если пользователь сказал «без вопросов, план». Иначе до 5 вопросов.

## Скрипты и активная фича

Корень = каталог с `.specify/` (`/root/web-chat`). Всегда `--json`. Без `FEATURE_DIR` из JSON не продолжай. Пути в отчётах — абсолютные.

| Скрипт | Когда |
|---|---|
| `.specify/scripts/bash/create-new-feature.sh --json --short-name '<slug>' --number N '…'` | specify |
| `.specify/scripts/bash/setup-plan.sh --json` | plan |
| `.specify/scripts/bash/setup-tasks.sh --json` | tasks |
| `.specify/scripts/bash/check-prerequisites.sh --json` | после plan |
| `.specify/scripts/bash/check-prerequisites.sh --json --require-tasks --include-tasks` | analyze / implement |
| `check-prerequisites.sh --paths-only --json` | только пути, **не** пишет `feature.json` |

Указатель (порядок): `SPECIFY_FEATURE_DIRECTORY` → `.specify/feature.json` → новый specify. Git-ветки нет: не создавать. `feature.json` в gitignore.

На этом хосте (LXC) лимит параллельных Task-воркеров: **1–2**. Координатор нужен только для длинного `tasks.md`; для docs-only as-is — implement в том же чате.

### Стоп / resume координатора

Стоп (`interrupt: true`): не стартовать воркеров, не начинать следующую фичу, кратко какие T = `[X]`.

Resume: явный диапазон T, следующая задача, известный долг, лимит 1–2. Не запускать второго координатора.

`[X]` ставить только после проверки файлов (и тестов, если задача про тест).

## Реестр фич web-chat

| # | Каталог | Зависимости | Когда начинать |
|---|---------|-------------|----------------|
| 000 | `000-sdd-bootstrap` | constitution | сразу после пост-установки SDD |
| 001 | `001-chat-and-ws` | 000 | после quickstart 000 |
| 002 | `002-agent-and-tools` | 001 | после quickstart 001 |
| 003 | `003-media-and-sd` | 002 | после quickstart 002 |
| 004 | `004-auth-and-ops` | 003 | после quickstart 003 |
| 005 | `005-forge-neo-webui` | 003, 004 | после закрытия 004 |
| 006 | `006-ops-hygiene` | 005 | после закрытия 005 |
| 007 | `007-llm-subagents` | 002, 003 | закрыта (baseline для 008) |
| 008 | `008-subagent-ui-visibility` | 007 | после закрытия 007 |
| 009 | `009-agent-web-search` | 007, 008 | после закрытия 008 |
| 010 | `010-web-search-grounding` | 009 | после закрытия 009 |
| 011 | `011-stream-ui-stability` | 006, 008 | закрыта (после 010) |
| 012 | `012-hidden-turn-cancel` | 001, 002, 011 | после закрытия 011 |
| 013 | `013-edit-send-regenerate` | 001, 006, 012 | после закрытия 012 |
| 014 | `014-regen-done-images` | 001, 003, 013 | после закрытия 013 |

Дальше — новые фичи поверх baseline (не AUDIT в этом реестре). 011–014 закрыты. Следующая фича — `/speckit-specify` по новому пункту реестра.

## Примеры

1. После `/speckit-specify` без маркеров clarification → **Рекомендуется**: `/speckit-plan`.
2. После `/speckit-implement` 000 со всеми `[X]` и удалённым устаревшим гайдом → **Рекомендуется**: `/speckit-specify` для `001-chat-and-ws`.
3. Analyze с CRITICAL → **Блокер**: править spec/plan/tasks, повтор `/speckit-analyze`; implement рано.

## Инварианты

1. Не гадай. Scope/security/UX неясность → маркер или Assumptions.
2. Читай skill перед командой; не сокращай шаги.
3. Конституция важнее ad-hoc.
4. Одна активная фича; не начинай 00N+1, пока 00N не закрыта, даже если `feature.json` уже сдвинулся.
5. Коммиты только по просьбе. Git на стенде может отсутствовать.
6. Не рестартить LLM/SD. Не править `.env` целиком. Не ломать `app/` в снимках as-is.
