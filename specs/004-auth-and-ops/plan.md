# Implementation Plan: Auth и эксплуатация (as-is)

**Branch**: `004-auth-and-ops` | **Date**: 2026-08-14 | **Spec**: [spec.md](./spec.md)

## Summary

Зафиксировать вход по cookie, trusted internal, Postgres+Alembic, health, retention timer, WireGuard `10.99.99.9`, systemd `web-chat.service`. Код и `.env` не менять.

## Technical Context

**Language/Version**: Python 3.11+, systemd, PostgreSQL 16

**Primary Dependencies**: session cookie, Alembic, asyncpg

**Storage**: `postgresql+asyncpg://…@127.0.0.1:5432/web_chat`

**Testing**: существующие auth tests; live cleanup запрещён на проде

**Target Platform**: LXC CT107 `192.168.88.38` / `10.99.99.9`

**Project Type**: production LAN stand

**Performance Goals**: health JSON за секунды; WS drain `SHUTDOWN_DRAIN_SEC=30`

**Constraints**: docs-only; не рестартить web-chat/LLM/SD в этой фиче; не читать `.env` целиком

**Scale/Scope**: один оператор (+ редкие доверенные учётки)

## Constitution Check

PASS I–IX. III UX>theater: auth на стенде включён как факт, не как требование усложнить дальше. VIII: Alembic only.

## Project Structure

```text
app/api/auth.py, users.py, health.py
app/middleware/session_auth.py, access_control.py, public_base_url.py
app/security/trusted_internal.py, rate_limit.py, passwords.py
app/services/auth_service.py, health_service.py, cleanup_service.py
deploy/web-chat.service, web-chat-cleanup.timer
restart.sh
deploy/wireguard/proxmox-lxc.md
```

## Complexity Tracking

Нет нарушений.
