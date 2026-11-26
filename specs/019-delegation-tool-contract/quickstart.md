# Приёмка 019-delegation-tool-contract

1. T022: coordinator → general → specialist, модель/URL совпадают; None сохраняется.
2. T023: запрещённый document SD, запрещённый preset tool, пустой набор, разрешённые
   вызовы и spawn; отказ до обработчика/SD semaphore, image-матрица не потеряна.
3. T024a/b: null/array/scalar/invalid JSON/schema; затем валидный вызов в том же ходе.
4. Соседние preset/override/subagent и полный suite без новых падений.
5. Handbook, свежая копия/SHA, узкий выпуск/restart без активной генерации, health.

Результат приёмки приведён ниже.


## Результат 2026-10-21

Приёмка выполнена, фича выпущена.
1. Send и Regenerate, явная модель и None, два уровня делегации проверены.
2. Запрет до SD semaphore/registry, пустой/неуказанный набор и image-матрица проверены.
3. JSON null/array/scalar/invalid и схема возвращают отказ; следующий вызов проходит.
4. Целевой пакет: 66 passed. Полный suite: 759 passed, 7 прежних failed,
   6 deselected; новых регрессий нет. Ruff: 140 прежних замечаний, новых нет.
5. HANDBOOK обновлён, исходные и выпущенные SHA сверены. Свежий полный архив
   и исходники отката: /var/backups/web-chat/pre-019-20261021/.
   Перед restart нет активных генераций/queued/busy jobs. После restart все
   сервисы health = ok, очередь 2/2, главная страница и /health = HTTP 200.

Команды в /var/tmp/web-chat-audit-20261016 (от nobody через audit_pytest.py,
в отдельном network namespace, interpreter /var/tmp/web-chat-locked-20261016):
- pytest -q -m 'not load' --timeout=25 --timeout-method=signal
- pytest -q tests/test_delegation_model.py tests/test_tool_permissions.py
  tests/test_tool_argument_recovery.py tests/test_tool_argument_validation.py
  tests/test_persistence_fault_matrix.py tests/test_integration_overrides.py
  tests/test_preset_tools.py tests/test_subagent_depth.py --timeout=25
Логи и backup-verification/release-files/health-after JSON находятся в контрольной копии.
Семь baseline-падений перечислены в docs/audit-progress.md, раздел T009.
