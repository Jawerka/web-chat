# Quickstart: 000-sdd-bootstrap

Приёмка governance. Прикладной код не собираем.

## Пререквизиты

- Каталог `/root/web-chat`
- Spec Kit skills: `.cursor/skills/speckit-specify/SKILL.md` существует
- Стенд может быть уже запущен (не рестартить ради этой проверки)

## Acceptance

1. Реестр: `test -f specs/README.md` и в файле есть строки `000-sdd-bootstrap` … `004-auth-and-ops`.
2. Конституция: файлы `.specify/memory/constitution.md` и `specs/memory/constitution.md` существуют и совпадают (`diff -q`).
3. Карта цикла: `grep -q 'Следующий этап' .specify/memory/next-steps.md`.
4. `completion_guidance` в `.specify/init-options.json` указывает на `.specify/memory/next-steps.md`.
5. `AGENTS.md` содержит раздел `SDD` и **не** содержит `sdd-agent-playbook.md`.
6. Файл `/root/web-chat/sdd-agent-playbook.md` отсутствует.
7. `grep -R 'sdd-agent-playbook' --exclude-dir=.cursor --exclude-dir=.specify --exclude-dir=specs/000-sdd-bootstrap AGENTS.md README.md specs/README.md` — пусто (в закрытой фиче 000 упоминание только в tasks/quickstart как факт удаления допустимо до вычистки; в AGENTS/README — запрещено).
8. Указатель: `cat .specify/feature.json` содержит `specs/000-sdd-bootstrap` до перехода к 001.
9. Здоровье стенда (без рестарта сервиса): `curl -sf -m 5 http://127.0.0.1:8090/api/health` возвращает JSON (поле `status` не обязательно менялось).

## Ожидаемый итог

Оператор и агент ведут работу по `specs/` + `/speckit-*`. Следующая фича: `001-chat-and-ws`.
