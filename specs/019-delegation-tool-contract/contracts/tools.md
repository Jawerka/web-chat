# Контракты

ToolExecutor(..., llm_model=None, allowed_tool_names=None): обратная совместимость;
явный пустой набор не разрешает ни одного tool. Spawn передаёт модель потомку.
Отказ политики: {"status":"rejected","error":"tool_not_allowed","tool":name}.
Отказ ввода: status=rejected,error=invalid_tool_arguments,tool и понятная detail.
parse_tool_arguments возвращает только dict либо LLMError; executor затем применяет
существующую схему. Coordinator/worker возвращают отказ в историю текущего вызова.
