# План: plan.md



Дата: 2026-10-16 · [Спецификация](spec.md). Roadmap T016 → T017 → T018.



## Суть и технический контекст

Python 3.12, asyncio.Queue + ThreadPoolExecutor, существующий FastAPI-монолит.

T016 проверяет done/cancelled Future до любого set_result/set_exception и до

запуска fn. T017 ограничивает queue.join и ожидание worker tasks одним deadline,

отменяет ожидания и сохраняет учёт физически не завершившихся thread Futures.

start явно пересоздаёт очередь/пул только когда прежние вызовы закончились.

T018 добавляет snapshot метрик в health и существующую сводку дашборда.

Новых зависимостей/БД/миграций нет; только синтетические блокировки в tests.



## Проверка конституции до/после дизайна — PASS

Spec до app; новая фича после принятой 016; одиночный LAN и простой монолит;

слой services не вводит integrations → api; мультимодальный контракт прежний;

поведение покрыто тестами, русские docs, схемных изменений нет; только web-chat

restart после проверенного выпуска. Один исполнитель, один активный цикл.

Исключений и неизвестных технологических решений нет.



## Структура и небольшие срезы

- T016: app/services/job_queue.py + tests/test_job_queue_liveness.py.

- T017: app/services/job_queue.py + tests/test_job_queue_shutdown.py.

- T018: app/services/job_queue.py, app/services/health_service.py,

  static/js/health.js, tests/test_job_queue_health.py (≤4 файла).

docs/HANDBOOK.md и spec acceptance дописываются после проверки.



## Выпуск и откат

Source SHA фиксируются до изменения; targeted/full baseline и UI обязательны.

Свежий backup и rollback files, узкий выпуск, restart только web-chat. Внешние

модели не рестартить; FD/процессный kill потоков не вводить. Физически зависший

поток остаётся ограничением Python; stop возвращается, start отказывается до завершения.


Интеграционная проверка T018: отдельная общая очередь на каждый тест; завершение в том же цикле событий предотвращает перенос worker между закрытыми pytest/TestClient loop.
