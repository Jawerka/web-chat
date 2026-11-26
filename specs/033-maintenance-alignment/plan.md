# План

1. Сохранить rollback исходников, Git index и конфигурации.
2. Извлечь regenerate в services/agent/regenerate_turn.py с явными зависимостями
   session factory и context budgeting; orchestrator остаётся фасадом.
3. Убрать безопасно исправляемый lint debt, уточнить тестовые контракты.
4. Проверить constraints/pip, расширение и JS; обновить ignore и документацию.
5. Исправить только LLM_MODEL, перенести проверенные исходники, restart web-chat.
6. Проверить health, зафиксировать доказательства и остаточный долг.

## Constitution check

PASS: spec до изменения, один активный пакет после приёмки 032, LAN scope,
без новых сервисов/архитектурных слоёв, изолированные тесты, только web-chat restart,
секреты не выводятся, базы меняются только штатными миграциями.
