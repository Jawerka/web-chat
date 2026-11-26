# Задачи 019-delegation-tool-contract

## Подготовка
- [X] T001 Проверить приёмку 018 и исходные SHA.
- [X] T002 Зафиксировать контракты и разделение T024a/b до реализации.
## US1 — T022
- [X] T003 [US1] Воспроизвести потерю модели в tests/test_delegation_model.py.
- [X] T004 [US1] Передать модель через orchestrator/executor/handler/runner.
## US2 — T023
- [X] T005 [US2] Проверить реальные запреты в tests/test_tool_permissions.py.
- [X] T006 [US2] Применить allowlist до ресурсов и registry, сохранить матрицу пресета.
## US3 — T024a/b
- [X] T007 [US3] Добавить строгий parse и восстановление хода после ошибочного ввода.
- [X] T008 [US3] Применить object/schema guard также к прямому executor.
## Приёмка
- [X] T010 [US2] Выбрать разрешающий SD пресет в tests/test_persistence_fault_matrix.py; сохранить все проверки commit/rollback.
- [X] T009 Выполнить quickstart.md, обновить документацию и выпустить пакет.

T001 → T002 → T003–T004 → T005–T006 → T007 → T008 → T009.
Один исполнитель, без параллельных изменений общей цепочки вызовов.
