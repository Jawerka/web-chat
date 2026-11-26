# Контракты отмены

complete_with_stream: cancel_event -> накопленный LLMCompletion, закрытый stream;
внешний Task.cancel -> CancelledError после cleanup. Без cancel_event обычный ответ.
_complete_or_cancel: пользовательская отмена -> TurnCancelled, внешний timeout/
Task.cancel -> прежнее исключение; дочерних запросов после выхода нет.
acquire_subagent_slot: acquired/timeout/cancelled как прежде; внешний Task.cancel
пробрасывается, все acquire/timeout/event ожидания завершены. Переданный permit
освобождает caller; непереданный успешно занятый permit освобождает сама функция.
