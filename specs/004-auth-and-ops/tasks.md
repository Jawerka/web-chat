# Tasks: Auth и эксплуатация (as-is)

## Phase 1: Setup

- [x] T001 Каталог `specs/004-auth-and-ops/`

## Phase 2: Foundational

- [x] T002 Контракт `contracts/auth-ops.md` и `health.json`
- [x] T003 Data-model User / owner / retention

## Phase 3: User Story 1 - Вход (P1)

- [x] T004 [US1] Сверить `app/api/auth.py` и trusted internal (read-only)
- [x] T005 [US1] Зафиксировать cookie и `/me` в contracts

## Phase 4: User Story 2 - Health (P1)

- [x] T006 [US2] Сверить `GET /api/health` на стенде (`ok ok ok`)
- [x] T007 [US2] HTML `/health` упомянут в contracts

## Phase 5: User Story 3 - Данные и VPN (P2)

- [x] T008 [US3] Зафиксировать Postgres, systemd, WireGuard, timer
- [x] T009 [US3] `systemctl is-active` web-chat, postgres, cleanup timer

## Phase 6: Polish

- [x] T010 Quickstart 004
- [x] T011 Status Implemented; реестр 000–004 закрыты
