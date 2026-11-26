# Модель состояния



Схема БД не меняется. Job хранит callable/args/kwargs, client Future, cancel_event,

queued_at и started_at. Queue хранит configured workers, worker Tasks, active jobs,

pending jobs и submitted thread Futures. Состояния: not_started → running →

draining → stopped; явный start из stopped только после завершения прежних thread

Futures. Возраст считается monotonic, абсолютное время/содержимое заданий не раскрываются.
