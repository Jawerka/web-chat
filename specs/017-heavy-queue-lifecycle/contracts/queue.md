# Контракты очереди



- run_sync сохраняет результат/исключение; после начала shutdown → ShutdownInProgress.

- Отменённое до старта ожидание не исполняет fn. Поздний результат не трогает done Future.

- stop(drain_timeout=N) ожидает не более N плюс ≤0.25s служебного времени в тесте;

  после срока queued/active client Futures получают JobCancelled, workers завершаются.

- Уже работающий поток может продолжиться; новый start до его реального окончания

  отклоняется ShutdownInProgress. После окончания явный start возвращает работоспособную очередь.

- health получает объект job_queue с configured_workers/live_workers/busy_workers,

  pending/oldest_wait_sec/oldest_running_sec, состоянием и незавершёнными потоками.

  Старое job_queue_pending сохраняется. При потере worker app/overall degraded.

- Дашборд отображает эти значения в существующей сводке, безопасно обрабатывает

  старый ответ без job_queue. Содержимое/названия пользовательских задач не публикуются.
