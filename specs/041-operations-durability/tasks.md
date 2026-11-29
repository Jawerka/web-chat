# Задачи 041

- [x] Ограничить pending heavy jobs, выдавать отказ при переполнении и показывать
  capacity в health; config, регрессия и прямой smoke-check добавлены.
- [x] F23: читать UTF-8-sig до UTF-8 и покрыть BOM fixture.
- [x] F09: DNS TTL, ограниченный кэш и полная замена UI-хостов; regression cases добавлены.
- [x] F22: лимиты DOCX ZIP/PDF и deadline extraction; regression cases добавлены.
- [x] restart.sh сохраняет логи по умолчанию; systemd unit получил hardening.
- [ ] Локально добавлены age-encrypted backups, AUTH_SECRET в зашифрованном архиве и smoke-сценарий SQLite+uploads с неверным ключом/tamper. Нужны Linux CI, recipient и независимый identity для CT107, проверка старых plaintext архивов и серверная restore-репетиция.
- [x] CI workflow для Ruff, Python 3.12 pytest, pip-audit, npm audit и build; проверка `.env.example` ↔ `Settings`.
- [x] pip-audit (локальные Python 3.12 зависимости): известных уязвимостей нет; npm audit: 0 vulnerabilities; расширение обновлено и build проходит.
- [x] F29: HANDBOOK помечает исторический статус и ведёт к актуальным audit/backlog; RUNBOOK обновлён до extension 1.0.4+.
- [x] F24: убраны утечки SQLite из тестовой фикстуры; полный suite проходит с `PytestUnhandledThreadExceptionWarning` как error.
- [x] F25: devDependencies обновлены, npm audit и build проходят.
- [x] Полный локальный изолированный suite: Python 764 passed/5 skipped, JS 44/44; Ruff clean.
- [ ] Live ops, Linux CI и backup/restore rehearsal.

## Статус

Очередь, F09, F22/F23, F24/F25, документация и локальные dependency audits
проверены. Локально реализованы encrypted backups и тестовый сценарий; остаются
настройка recipient/identity, Linux CI, серверная restore-репетиция и
серверная/браузерная приёмка.
