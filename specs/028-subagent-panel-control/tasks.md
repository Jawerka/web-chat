# Tasks: Управление деревом субагентов

**Input**: spec.md, plan.md, research.md, data-model.md и contracts/websocket-controls.md  
**Prerequisites**: обязательные задачи T001–T045 приняты; фича 028 активна  
**Tests**: обязательны regression tests для каждого observable behavior change.

## Phase 1: Story 1 — Дерево поручений (P1)

**Goal**: Два уровня запусков видны в панели и сохраняются после F5.

- [x] T046.1 Добавить nullable model_name и retry metadata в SubagentRun через additive Alembic migration; обновить repository create/read.
- [x] T046.2 Записывать фактическую модель и безопасный public metadata в status/snapshot; добавить status/reconciliation tests.
- [x] T046.3 Добавить expandable tree в static/js/chat-messages.js и CSS; показать parent, role, цель, model, state, elapsed, summary; не выводить trace.
- [x] T046.4 Пройти targeted tests и browser acceptance дерева до/после F5; обновить T046 evidence.

## Phase 2: Story 2 — Отдельная отмена ветки (P1)

**Goal**: Отмена одного run не затрагивает его соседей; whole-turn Stop остаётся прежним.

- [x] T047.1 Создать process-local registry per-run cancel events/tasks; runner регистрирует и снимает handle через finally.
- [x] T047.2 Добавить conversation-scoped subagent_cancel WebSocket control с owner/run scope validation и descendant cascade.
- [x] T047.3 Добавить UI control для активной ветки; исполнять cancel/finish race идемпотентно.
- [x] T047.4 Добавить async regression: A + A1 cancel, независимый B продолжает, чужая беседа отклоняется, whole-turn cancel проходит.

## Phase 3: Story 3 — Явный retry (P2)

**Goal**: Оператор явно повторяет только failed run; исходный run и siblings не меняются.

- [x] T048.1 Сохранять retry_input_json и retry_of_run_id; применять миграцию и repository checks.
- [x] T048.2 Добавить retry service/control: validate failed + conversation scope, создать один новый run, восстановить frozen inputs, пройти текущие role/depth/budget checks.
- [x] T048.3 Добавить UI Retry с предупреждением о повторном внешнем действии; не показывать кнопку для других статусов.
- [x] T048.4 Добавить tests на новый id/lineage/input equality, original immutability, permissions, limits, one explicit retry only.

## Phase 4: Validation

- [x] Применить Alembic на отдельной PostgreSQL и проверить legacy rows.
- [x] Выполнить Ruff и focused tests, затем isolated suite.
- [x] Выполнить quickstart browser acceptance и записать результаты в docs/audit-progress.md.
- [x] Обновить HANDBOOK и реестр specs; никаких commits до просьбы владельца.

## Dependencies

T046.1 → T046.2 → T046.3 → T046.4 → T047.1 → T047.2 → T047.3/T047.4 → T048.1 → T048.2 → T048.3/T048.4 → Validation.

T047 сохраняет существующую отмену целого хода. T048 использует tree/status contract из T046 и run-control из T047.
