# Feature Specification: Auth и эксплуатация (as-is)

**Feature Branch**: `004-auth-and-ops`

**Created**: 2026-08-14

**Status**: Implemented

**Input**: User description: "As-is снимок auth, Postgres, health, retention, WireGuard, systemd, trusted internal. Код не менять."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Вход и изоляция (Priority: P1)

На стенде с включённым входом оператор логинится паролем, получает сессию и видит только свои беседы. Без входа защищённые страницы перенаправляют на форму. Доверенные внутренние адреса (модель, SD) могут скачивать медиа без cookie.

**Why this priority**: Иначе vision и чужие вкладки ломаются.

**Independent Test**: Без cookie `/` → форма входа; с сессией — чат; health JSON с localhost доступен как настроено.

**Acceptance Scenarios**:

1. **Given** вход включён, **When** оператор открывает чат без сессии, **Then** попадает на вход.
2. **Given** валидный логин/пароль, **When** входит, **Then** работает чат и API от его имени.
3. **Given** запрос медиа с адреса модели, **When** IP в доверенных внутренних, **Then** облегчённая ссылка отдаётся без cookie.

---

### User Story 2 - Живость стенда (Priority: P1)

Оператор и агент проверяют, что чат, модель, SD, база и MCP живы. Есть JSON для скриптов и HTML-дашборд за последний час.

**Why this priority**: Первый шаг диагностики по инструкции агентов.

**Independent Test**: JSON health содержит статусы модели, SD, БД; HTML `/health` открывается (после входа, если требуется).

**Acceptance Scenarios**:

1. **Given** работающий стенд, **When** запрашивают JSON health с localhost, **Then** видны агрегированный статус и службы.
2. **Given** таймауты конфигурации, **When** MCP timeout ≤ HTTP timeout к SD, **Then** health помечает timeouts как проблему.

---

### User Story 3 - Данные, VPN, служба (Priority: P2)

Данные чата живут в Postgres на localhost. Старые загрузки/генерации и корзина чистятся таймером. Удалённый доступ — WireGuard, не Tailscale. Процесс чата — systemd unit; LLM и SD на других машинах этим unit не управляются.

**Why this priority**: Эксплуатация, не ежедневный ввод сообщения.

**Independent Test**: `systemctl is-active web-chat postgresql@16-main`; интерфейс `wg` имеет `10.99.99.9` если VPN поднят.

**Acceptance Scenarios**:

1. **Given** production URL базы Postgres, **When** стартует сервис, **Then** схема доводится миграциями, не ручным SQL.
2. **Given** включённый timer очистки, **When** проходит ночь, **Then** retention отрабатывает без ручного `pytest cleanup` на проде.
3. **Given** оператор вне LAN, **When** подключён WireGuard, **Then** открывает чат по VPN URL.

---

### Edge Cases

- `AUTH_ENABLED=false` на dev — cookie не обязательна; не цель ослабить прод без просьбы.
- Rate limit можно выключить для одного оператора.
- Бэкап БД — скрипты в `scripts/` / `deploy/`; восстановление со стопом сервиса.
- `.env` не читать целиком агенту.
- pytest с live cleanup на production запрещён.

## Requirements *(mandatory)*

- **FR-001**: При включённом входе MUST требоваться сессия для UI и API, кроме явно публичных/доверенных путей.
- **FR-002**: Доверенные внутренние IP MUST иметь доступ к медиа для модели/SD без cookie.
- **FR-003**: MUST быть JSON и HTML проверки здоровья с LLM, SD, БД, диском, MCP.
- **FR-004**: Production MUST использовать Postgres на localhost; миграции — штатный путь проекта.
- **FR-005**: Retention MUST запускаться таймером, не ручным удалением живых бесед тестами.
- **FR-006**: Удалённый доступ MUST описываться как WireGuard; Tailscale снят.
- **FR-007**: Рестарт чата MUST не рестартить LLM/SD.
- **FR-008**: Снимок MUST NOT менять auth/ops код и `.env`.

## Success Criteria *(mandatory)*

- **SC-001**: Неавторизованный браузер не видит чужие беседы при включённом входе.
- **SC-002**: Проверка здоровья с localhost отвечает за несколько секунд и показывает состояние ключевых служб.
- **SC-003**: Оператор по инструкции агентов перезапускает только чат, не хосты модели и рисовалки.
- **SC-004**: Docs-only: конфигурация стенда не меняется этой фичей.

## Assumptions

- На текущем стенде вход включён, Postgres 16, nginx нет, Docker нет.
- VPN адрес `10.99.99.9`, LAN `192.168.88.38`.
- Секреты остаются в `.env`.
