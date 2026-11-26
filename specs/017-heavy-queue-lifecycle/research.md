# Решения



- Guard Future.done перед любым завершением и перед стартом отменённой job.

  Вместо перезапуска погибших workers устранить воспроизведённый InvalidStateError.

- Deadline начинается в stop и включает q.join даже при qsize=0, если job уже

  выполняется. После срока ожидающие/активные клиенты получают отмену, workers

  отменяются с коротким ограниченным ожиданием; ThreadPool shutdown(wait=False).

- Нельзя убить работающий поток: хранить submitted concurrent Futures до done;

  явный start не создаёт новый executor пока они не завершены. Режим после stop

  отклоняет lazy run_sync; явный start после освобождения пересоздаёт очередь/пул.

- Метрики строятся из публично учитываемых pending/active jobs и worker Tasks,

  не из приватных полей ThreadPoolExecutor. Возраст по monotonic.

- Очередь отображается в существующей сводке /health, без новой страницы/SPA.
