# Research: 000-sdd-bootstrap

## Решение: skills Spec Kit, не slash-файлы с точкой

- **Decision**: integration `cursor-agent`, `invoke_separator: "-"`, skills в `.cursor/skills/speckit-*/SKILL.md`.
- **Rationale**: установленный CLI 0.16.3 так инициализирует проект; агент Cursor зовёт `/speckit-specify`.
- **Alternatives considered**: Copilot/Claude (другой каталог команд); PyPI `specify-cli` (не официальный).

## Решение: операционка в next-steps + AGENTS, не внешний гайд

- **Decision**: цикл, гейты, реестр и формат «Следующий этап» живут в `.specify/memory/next-steps.md` и разделе SDD в `AGENTS.md`. Одноразовый гайд установки удаляется.
- **Rationale**: пользователь потребовал не опираться на гайд после интеграции.
- **Alternatives considered**: оставить гайд в корне (запрещено); патчить skills русскими хвостами (ломает `--force`/upgrade).

## Решение: docs-only implement

- **Decision**: tasks 000 правят только governance/docs и удаляют гайд.
- **Rationale**: конституция II/VIII и забор плана — не ломать стенд.
- **Alternatives considered**: рефакторинг оркестратора в 000 (вынесен в будущие фичи, не в реестр снимков как код).

## Решение: нет git-веток

- **Decision**: каталоги `specs/NNN-slug/`, указатель `.specify/feature.json`.
- **Rationale**: репозиторий без git; скрипты Spec Kit это допускают.
- **Alternatives considered**: `git init` ради веток (вне scope, риск для стенда).
