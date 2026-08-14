# Контракт агентского входа SDD

Поведение, которое MUST соблюдаться после 000. Не HTTP API.

## Команды Cursor

Агент MUST принимать slash с дефисом: `/speckit-constitution`, `/speckit-specify`, `/speckit-clarify`, `/speckit-plan`, `/speckit-tasks`, `/speckit-analyze`, `/speckit-implement`, `/speckit-checklist`, `/speckit-converge`.

## Обязательные чтения

1. `.cursor/skills/speckit-<имя>/SKILL.md` перед соответствующей командой.
2. `.specify/memory/constitution.md` при plan/analyze/implement.
3. `.specify/memory/next-steps.md` для секции «Следующий этап».
4. `specs/README.md` для выбора следующей фичи.

## Запреты

- Ссылки на `sdd-agent-playbook.md` после закрытия 000.
- Патч `app/` / `templates/` / `static/` / `tests/` в рамках 000.
- Старт 001, пока 000 не все обязательные tasks `[X]` и не прогнан этот quickstart.
