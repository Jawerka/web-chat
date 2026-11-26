# Задачи

- [x] T001 Сохранить rollback и исходное состояние Git.
- [x] T002 Извлечь regenerate без изменения поведения.
- [x] T003 Проверить зависимости, JS/extension tests и сборку.
- [x] T004 Актуализировать ignore, инструкции, backlog и конфигурацию модели.
- [x] T005 Полная isolated приёмка и выпуск с health/model_matches.
- [x] T006 Подготовить проверяемый Git diff без commit/push до явного запроса.


## Доказательства 2026-11-26

- Полный isolated network-namespace suite: 709 passed, 3 skipped (PostgreSQL
  opt-in и backup smoke), 7 deselected (live/load); Ruff clean.
- Отдельный PostgreSQL: 5 passed, включая upgrade/downgrade архива и MCP
  одновременно с активной chat DB session.
- Node: 9 passed. Расширение: чистый npm ci по lock, 36 passed, без skips;
  сборка esbuild прошла. Ресурсы refs/ не входят в Git, synthetic fixtures обязательны.
- Smoke новой SQLite: imports, migrations, seed и HTTP прошли.
- UI staging: old/new/send/regenerate/F5/direct search sources; mobile open/Escape close.
- Production: web-chat active, restart count 0 после выпуска, health app/LLM/SD/DB/MCP
  ok, workers 2/2, pending 0, model_matches=true. Настроена доступная qwen38 модель;
  реальный /chat/completions вернул HTTP 200. MCP: 7 direct tools, spawn/fetch нет.
- Все constraints совпали с установленными версиями, pip check clean.
- До работ сохранены исходники, .git/index, конфигурация и staged/unstaged patches:
  /var/backups/web-chat/maintenance-20261126/source-and-git-before.tar.gz (mode 600).
- git diff --check clean. Credential-pattern scan не нашёл кандидатов ключей
  в Git-visible files; .env, runtime data, backup и browser refs игнорируются.
- Владелец явно разрешил commits и push; полный проверенный snapshot отправляется в origin/main.

## Ограничения

SD/vision/browser с настоящей моделью не прогонялся; проверены health и изолированные
регрессии, реальный LLM completion. Внешние PVE/NAS backups не проверялись;
после переноса октябрьских снимков на компьютер владельца на CT свободно
примерно 7.3 GB. 105 файлов (3.88 GiB) сверены по SHA-256 и размеру;
свежие копии и текущий rollback остаются на сервере.


Репозиторий опубликован: f96b3dd (проверенный snapshot), 98285e4 (права исходников).
origin/main, рабочий сервер и локальный repository синхронизированы.
