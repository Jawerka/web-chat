# Research: 013-edit-send-regenerate

## R1 — Почему PATCH без regenerate

**Decision**: T017 (006) ввёл синхронный `_sendInFlight` в `sendMessage` и `runRegenerate` с no-op при повторе. Edit+Send вызывает `_submitEdit` из `sendMessage` **после** установки lock; старый `runRegenerate` выходил на `_sendInFlight` без лога.

**Rationale**: Защита от двойного клика (FR-012) случайно сломала вложенный вызов одного жеста.

**Alternatives considered**:
- Снимать lock перед regenerate — открывает окно второго Send.
- Отдельный WS `edit_and_regenerate` — лишний протокол.

## R2 — nestedFromSend и владение lock

**Decision**: При `nestedFromSend: true` `runRegenerate` не выставляет и не снимает `_sendInFlight`; lock держит `sendMessage` до своего `finally`.

**Rationale**: Иначе вложенный `finally` снимает lock родителя до завершения всего жеста.

**Alternatives considered**:
- Счётчик reentrancy — over-engineering для одного оператора.
- Перенести lock ниже edit-ветки — ломает блокировку до PATCH/preload.

## R3 — Диагностика пропуска

**Decision**: Ранний return в `runRegenerate` пишет `Перегенерация пропущена: …` с причиной (streaming, socket, preload, send lock).

**Rationale**: Отличить «lock edit+send» (исправлено) от «реально занято» при приёмке.

## R4 — Граница с 012

**Decision**: 012 не расширять. Симптом 18:16 — нет `ack`, нет WS; это клиентский lock, не sync race.

**Rationale**: Разные FR и тесты; смешение усложнит analyze.
