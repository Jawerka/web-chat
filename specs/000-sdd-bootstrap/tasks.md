# Tasks: SDD bootstrap

**Input**: Design documents from `/specs/000-sdd-bootstrap/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: не запрошены — pytest не добавляем.

**Organization**: docs-only. Не править `app/`, `templates/`, `static/`, `tests/`, `extensions/`.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Подтвердить тулчейн Spec Kit

- [x] T001 Проверить 10 skills в `.cursor/skills/speckit-*/SKILL.md` и `ai_skills: true` в `.specify/init-options.json`
- [x] T002 Проверить `.specify/feature.json` указывает на `specs/000-sdd-bootstrap`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Конституция, карта цикла, язык, реестр

- [x] T003 Сверить `.specify/memory/constitution.md` и `specs/memory/constitution.md` (идентичны, без web-visor)
- [x] T004 [P] Проверить `.specify/memory/next-steps.md` и ключ `completion_guidance` в `.specify/init-options.json`
- [x] T005 [P] Проверить `.cursor/rules/web-chat-speckit-lang.mdc` (русский, Следующий этап)
- [x] T006 Заполнить реестр 000–004 в `specs/README.md`

**Checkpoint**: Foundation ready

---

## Phase 3: User Story 1 - Оператор видит, как менять продукт (Priority: P1)

**Goal**: Реестр + конституция доступны человеку

**Independent Test**: `specs/README.md` и `specs/memory/constitution.md` открываются

- [x] T007 [US1] Убедиться, что `specs/README.md` описывает домены 000–004 и правило одной активной фичи
- [x] T008 [US1] Добавить короткий указатель SDD в `README.md` (таблица документации)

**Checkpoint**: US1

---

## Phase 4: User Story 2 - Агент без внешнего гайда (Priority: P1)

**Goal**: AGENTS.md самодостаточен; playbook удалён

**Independent Test**: нет файла `sdd-agent-playbook.md`; в `AGENTS.md` есть раздел SDD

- [x] T009 [US2] Раздел SDD и таблица команд в `AGENTS.md` без ссылки на playbook
- [x] T010 [US2] Сверить `specs/000-sdd-bootstrap/contracts/agent-entry.md` с текстом `AGENTS.md`
- [x] T011 [US2] Удалить `/root/web-chat/sdd-agent-playbook.md`
- [x] T012 [US2] Вычистить рабочие ссылки на `sdd-agent-playbook` из `AGENTS.md` и `README.md`

**Checkpoint**: US2

---

## Phase 5: User Story 3 - Рабочий чат не ломается (Priority: P1)

**Goal**: Прикладной код и стенд не затронуты

**Independent Test**: hash `app/main.py` стабилен; `/api/health` отвечает

- [x] T013 [US3] Не вносить правок в `app/`, `templates/`, `static/`, `tests/`, `extensions/`
- [x] T014 [US3] Проверить `curl -sf -m 5 http://127.0.0.1:8090/api/health`

**Checkpoint**: US3

---

## Phase 6: Polish

- [x] T015 Обновить статус 000 в `specs/README.md` на «закрыта»
- [x] T016 Прогнать `specs/000-sdd-bootstrap/quickstart.md` § acceptance
- [x] T017 Пометить `specs/000-sdd-bootstrap/spec.md` Status: Implemented

---

## Dependencies & Execution Order

- Setup → Foundational → US1 → US2 (T011 удаление гайда после T009–T010) → US3 → Polish
- T004 и T005 параллельны после T003
- Лимит воркеров 1–2; для этой фичи координатор не нужен

## Implementation Strategy

Сначала проверить уже созданные governance-файлы, затем удалить гайд, затем health и quickstart.
