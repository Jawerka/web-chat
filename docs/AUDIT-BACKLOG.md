# Технический долг web-chat

Актуально: 2026-11-28. Полная ревизия и доказательства: [AUDIT-2026-11-28.md](AUDIT-2026-11-28.md).
Исторические основания: AUDIT-2026-10-15.md,
AUDIT-IMPLEMENTATION-PLAN.md; доказательства: audit-progress.md.

## Выполнено

- Аудит F01–F20 и roadmap T001–T054 завершены и приняты в октябре.
- Функция субагентов удалена по запросу владельца (032); прежние рекомендации
  развития дерева, ролей и worker не являются текущим backlog.
- 032 принята 26 ноября: isolated Python suite, PostgreSQL archive roundtrip,
  UI old/new/send/regenerate/F5/direct search на mock-интеграциях.
- Корректирующий пакет 033: восстановление неподтверждённой отправки после F5,
  единая фильтрация мёртвых полей истории, согласованные тесты превью/лимитов,
  lint cleanup; regenerate и sidebar выделены из больших модулей.
- Версии Python-зависимостей соответствуют constraints-py312-linux.txt;
  metadata расширения package/lock/manifest согласованы на 1.0.4.

## Оставшиеся улучшения

### Повторная ревизия 2026-11-28

- **037 · P0/P1 security + durability:** owner/admin route matrix, MCP bearer
  token и conversation scope, upload backup/key restore rehearsal. Локально
  реализованы admin guards, gallery owner checks, URL policy, history fetch
  removal, MCP session bearer/scopes/owner scope, login redirect/throttle и
  защита upload retention. Production full backup включает uploads и закрытые
  права архива; listener MCP пока привязан к общему WEB_HOST и требует проверки
  ограничения LAN/WG. Независимое шифрование ключевого материала, pytest,
  backup/restore rehearsal и live-приёмка ещё нужны. Детали и точные ограничения —
  [AUDIT-2026-11-28.md](AUDIT-2026-11-28.md), раздел «Ревизия 2».
- **038 · P1 SD correctness/UX:** seed и infotext по кадрам, отмена без потери
  готовых изображений, cancel-aware semaphore, независимый progress, слоты,
  retry/error card, asset-based attach/lightbox и карточка параметров.
  Спецификация создана. Последовательный txt2img сохраняет отдельные параметры
  кадра и стримит asset по готовности; img2img-варианты учитываются в общем
  бюджете; progress вынесен из heavy queue; добавлен слот/ошибка/повтор. Ruff,
  compileall и JS 38/38 проходят. Остаются Python pytest из-за отсутствия
  SQLAlchemy и приёмка поведения повторного запуска. DB-изображения прикрепляются
  ссылкой без копии BLOB; lightbox ограничивает навигацию сообщением, показывает
  параметры SD и копирует seed, скачивание использует исходное имя. Остаются
  Python-тесты, live сценарии/скриншоты и выпуск.
- **039 · P1/P2 chat UX:** создана спецификация. Локально добавлен сегментный
  выбор режимов с синхронизацией select/API и короткими согласованными подписями.
  Каскадное удаление сообщений отложено на 8 секунд и отменяется через toast;
  gallery/macros/logs заменили native confirm доступным диалогом. Vendored
  markdown-it 14.3.3 заменил regex-рендерер, DOMPurify сохранён, Node-проверки
  покрывают fenced code, списки и unsafe URI. Soft-delete бесед можно отменить
  через toast; черновики сохраняются до окончательного удаления. Список бесед
  получил кнопку с `aria-current`, новый чат переиспользует пустую беседу;
  мобильная верхняя панель показывает название и меню. Edit banner с отменой и
  Escape добавлен и покрыт Node-регрессией. Галерея синхронизирует lightbox с
  фильтрами и прячет destructive actions в меню обслуживания. Настройки теперь
  сгруппированы по области сохранения; галерея показывает дату, источник, размер
  и ссылку на исходную беседу для связанных DB-assets. Остались browser
  keyboard/touch QA и live-проверка.
- **040 · P2 visual system:** создана спецификация. Локально добавлены warning/
  on-color/surface-hover токены, глобальный reduced-motion и тема
  light/dark/system. Контраст ключевых foreground/background пар — 4.5:1+,
  проверяется Node-регрессией. Удалён alias-слой CSS чата, снижены glow/scale,
  touch target нижней панели увеличен до 40×40, ссылки страниц перенесены в
  клавиатурно доступное меню «Ещё». Удалены неиспользуемые `.modal*` стили после
  поиска ссылок; logs-panel и upload-toast оставлены, так как ещё используются.
  Настройка шрифта управляет корневым rem размером и типографическими токенами.
  Осталась browser QA 1440/390.
- **041 · P1/P2 operations:** pending heavy jobs ограничены конфигом и 503/
  понятным tool-ответом; F09 DNS TTL + replace, F22 extraction budgets, F23 BOM,
  restart log retention, systemd hardening, CI workflow и env drift test добавлены
  локально; HANDBOOK/RUNBOOK приведены к актуальным ссылкам/runtime. Остаются
  backup key/restore rehearsal, выполнение CI audits, F24/F25,
  F29, полноценный pytest и live ops.

Ограниченный live smoke через UI выполнен; серверная приёмка и выпуск ожидают
SSH-доступ к CT107. Не коммитить и не развёртывать непроверенную совокупность
изменений.

### Проверка и приёмка 2026-11-29

- Полный изолированный suite на Windows/Python 3.12: **764 passed, 5 skipped**.
  `PytestUnhandledThreadExceptionWarning` включён как error; SQLite утечки в
  REST-turn и sync `TestClient` фикстуре устранены. Остались три сторонних
  deprecation warning (Starlette/httpx и per-request cookies), без ошибок тестов.
- `ruff check app tests`: clean; Node suite: **44/44**.
- Python dependency audit выявил advisory в 17 пакетах; исправленные версии
  обновлены в `constraints-py312-linux.txt`, повторный `pip-audit --local`:
  **No known vulnerabilities found**. Ограниченный Linux lock целиком не
  разрешается на Windows из-за `uvloop`; аудит установленной среды прошёл.
- Booru extension: `npm audit` — **0 vulnerabilities**, Vitest **36/36**,
  production build успешен.
- Живой CT107 UI доступен только через встроенный браузер: одиночный и 4-frame
  txt2img, два последовательных chat запроса, img2img из MediaAsset, cancel,
  F5 и web search проверены. Health показывает `ok`; настройки/checkpoint агент
  не открывал/не сохранял. Документный upload не проверен — file chooser недоступен в текущем
  browser bridge. Web UI ещё содержал слабую bootstrap-пару логина; пароль не
  менялся.
- Скриншоты и browser QA ровно 1440/390 не получены: IAB viewport около 669px,
  инструмент не предоставляет resize. Не проверены touch/screen-reader,
  фильтрованный lightbox, параметры, тема/reduced-motion и полный набор gallery.
- Не выполнены deployment/rollback, backup encryption и restore rehearsal,
  подтверждение LAN/WG listener на CT107. SSH из этой среды запрещён; не
  коммитить/публиковать/развёртывать эту совокупность изменений до выполнения
  серверных пунктов и отдельного контролируемого релиза.
- Последующие health-снимки показали разные текущие значения SD checkpoint.
  Из этой сессии checkpoint/settings не открывались и не сохранялись; причина
  расхождения неизвестна, поэтому владелец должен сверить выбранную модель перед
  следующей рабочей генерацией.

Приоритет после ревизии035 (пункты, ещё актуальные):

- P1: backup encryption с независимым ключом и временная restore rehearsal;
  проверить PVE/NAS расписание. На CT не найден отдельный backup timer, это не
  доказывает отсутствия внешнего резервирования.
- P1: подтвердить MCP bind/firewall LAN/WG и текущий SD checkpoint на сервере.
- P1: Linux CI для закреплённых Python 3.12 constraints; локальный Windows
  suite уже прошёл.
- P2 UX: поиск макросов,
  кликабельные проверенные citations; состояние модели/recipe рядом с результатом.
- P2 SD: отдельно диагностировать шум dacaoo2 merge. NovaFurryAMV60 после
  исправления определения семейства/Qwen-модулей и выбора checkpoint проверена
  реальными txt2img/img2img без шума. Не считать merge исправленной автоматически.
- P2: UX search macros, citations; live RAG сейчас выключен.

1. Продолжить разделение chat.js (около 3 400 строк): синхронизация истории,
   progress и lightbox. Сохранять реальные браузерные регрессии, постепенно
   заменяя хрупкие проверки исходного текста тестами поведения.
2. Обычный turn в orchestrator остаётся большим; выделять отдельно по границам
   подготовки контекста и исполнения, не совмещать с изменением протокола.
3. Подтвердить PVE/NAS расписание и восстановление. Октябрьские rollback-снимки
   уже перенесены на компьютер владельца с полной SHA-256 сверкой (см. audit-progress.md).
   На CT нет отдельного backup timer;
   это не доказывает отсутствия внешнего резервирования.
4. Расширять матрицу live SD по семействам. Ревизия035 проверила NovaAM txt2img,
   img2img/F5, vision,4формата документов и web_search; все checkpoints и
   сочетания параметров не перебирались. Набор экстракторов использует fixtures.
5. Установщик использует constraints Python 3.12 Linux; общий минимум проекта
   3.11 не является обещанием валидации этого lock-набора на 3.11/других ОС.

Исторические P0 «разбить agent_orchestrator.py/chat.js» частично выполнены:
старые файлы уже не соответствуют состоянию июльского аудита. DI container,
новый frontend store и иные инфраструктурные переделки не вводятся без
измеримой потребности для однопользовательского LAN-приложения.

## Выпуск и репозиторий

Последний сохранённый baseline — e14d4c7. Пакет035 установлен и защищён
rollback-архивами, новые изменения пока не закоммичены и не отправлены.
Существующие изменения не сбрасываются и не переиндексируются без запроса.

### Дополнение 2026-11-29: шифрование backup

В локальной рабочей копии добавлены age-encrypted `.tar.gz.age`, обязательные
recipient и `AUTH_SECRET`, зашифрованная копия `AUTH_SECRET` в архиве,
совместимость restore со старыми plaintext `.tar.gz`, обработка обоих форматов
в rotation/list, а также smoke-тест SQLite+uploads с проверкой wrong-key/tamper.
Smoke пропущен локально (Windows без POSIX Bash/age); Linux CI теперь ставит age
и должен выполнить сценарий. На CT107 конфигурация ключа, тестирование restore
во временной БД и проверка старых plaintext архивов ещё не выполнены. `bash -n`
для изменённых backup shell-скриптов проходит. При повторной browser-проверке
сохранённая история чата отобразилась, но прямые запросы `/api/health` дважды
завершились timeout.

### Статус выпуска 2026-11-29

Пункты backup encryption, temporary restore rehearsal, deploy/rollback и MCP firewall подтверждены; подробности и ограничения записаны в `audit-progress.md`. Пакеты 035–041 развернуты на CT107, ветка локально не отправлена. End-to-end доступ через WireGuard с рабочего компьютера и визуальная UI-приёмка не подтверждены; checkpoint в данный момент XL, работает batch 2/10, причина отличия от снимка 28.11 неизвестна. Старые plaintext backups оставлены с mode 600.
