# sd-webui-character-aliases

Расширение для **Stable Diffusion WebUI** (A1111 / Forge / **Forge Neo**): `@alias` для positive prompt — автоподсказка и подстановка тегов персонажей.

Расположение в репозитории: **`extensions/sd-webui-character-aliases/`**

## Возможности

- Вкладка **Character Aliases** — просмотр и локальное редактирование алиасов (alias, label, tags/body)
- **Import from web-chat** — загрузка `GET /api/prompt-macros` в `data/aliases.json` (без автосинхронизации). Совпадающие ключи обновляются из web-chat, локальные SD-only записи сохраняются. Предыдущий каталог копируется в `data/aliases.before-import.json` при каждом успешном импорте. Некорректный или пустой ответ не заменяет каталог.
- **Autocomplete** при `@` в positive prompt (txt2img / img2img) — вставляет теги из `body`, не `@alias`
- **Expand before Generate** — оставшиеся `@alias` в промпте разворачиваются перед генерацией

Пример: `@rainbow dash` → подсказка `rainbow_dash` → в промпт вставляется полный список тегов.

## Требования

- Текущий Forge Neo: **`http://192.168.88.52:7860`**. Историческая схема ReForge с sleep daemon на7860 и WebUI на7861 не обязательна.
- web-chat с `/api/prompt-macros` (для импорта)
- SD-хост (например `192.168.88.52`) в trusted internal web-chat (через `SD_WEBUI_URL` в `.env`)

## Установка

С хоста web-chat: [«Деплой SD-расширений»](../README.md#деплой-sd-расширений-этот-хост). Вручную на SD:

```bash
# на хосте SD (.52)
cd /path/to/stable-diffusion-webui/extensions
ln -s /path/to/web-chat/extensions/sd-webui-character-aliases sd-webui-character-aliases
```

Текущий каталог на Windows: `Z:\sd-webui-forge-neo\extensions\sd-webui-character-aliases` (на SD-хосте — `D:\AI\sd-webui-forge-neo\extensions\sd-webui-character-aliases`). Старый deploy-скрипт для ReForge нельзя применять к Neo без проверки пути назначения.

Для JS достаточно обновить страницу. Изменение Python требует перечитывания расширений. В текущей установке **Reload UI делает полный перезапуск WebUI с таймером около60секунд** (уточнение владельца). Дождитесь восстановления7860 и обновите страницу. Не повторяйте импорт из старой страницы во время перезагрузки. Изменение каталога через Import/Save перезапуска не требует.

## Настройка

| Способ | Параметр | Пример |
|--------|----------|--------|
| Settings → Character Aliases | Web-Chat base URL | `http://192.168.88.38:8090` |
| Settings → Web-Chat Bridge | (fallback URL) | тот же URL |
| CLI (`webui-user.sh`) | `--web-chat-url` | задаётся расширением **web-chat-bridge** (общий для обоих) |

Приоритет URL: **Character Aliases** → **Web-Chat Bridge** → **CLI bridge** → default.

Другие опции:

- **Expand @alias before generation** — подстановка перед Generate (по умолчанию вкл.)
- **Autocomplete @alias in positive prompt** — автоподсказка (по умолчанию вкл.)
- **Default category tab** — категория по умолчанию на вкладке

## Первый запуск

1. Settings → укажите URL web-chat (если не задан у bridge).
2. Вкладка **Character Aliases** → **Import from web-chat**.
3. В txt2img positive prompt наберите `@rainbow` → выберите алиас → теги вставятся в промпт.

Данные хранятся в `extensions/sd-webui-character-aliases/data/aliases.json` (не коммитится).

## Направление синхронизации и конфликты

Экспорт web-chat — JSON API `GET /api/prompt-macros`; кнопка Import в SD читает его
по сети. Это ручное одностороннее объединение **web-chat → SD**. Отдельных кнопок
экспорта JSON в UI, импорта JSON в web-chat и обратного экспорта **SD → web-chat**
сейчас нет. Автоматической фоновой синхронизации также нет.

- Новый ключ web-chat добавляется в SD после Import; существующий обновляется,
  включая название, категорию и многострочный текст с LoRA-тегами.
- Локальная правка совпадающего ключа в SD не меняет web-chat и будет заменена
  при следующем Import. Для постоянных общих изменений редактируйте `/macros`.
- SD-only ключи остаются. Поэтому удаление в web-chat не удаляет запись из SD,
  а переименование оставляет старый ключ и добавляет новый. Это сохранение данных,
  а не зеркальная синхронизация. Одинаковые ID после переименования не используются
  для удаления старого ключа; сопоставление идёт по нормализованному alias.
- Пустой экспорт не очищает SD, а возвращает ошибку с сохранением каталога.
- Повторный Import не создаёт дубликатов одинаковых ключей. Перед успешной записью
  сохраняется предыдущий каталог; ошибка сети/формата не заменяет данные.

JS читает алиасы через встроенный маршрут A1111 `file=` (как tag-autocomplete), **без** отдельных FastAPI-эндпоинтов.

## Troubleshooting

- Импорт читает [`/api/prompt-macros`](../../app/api/prompt_macros.py) — те же `@alias`, что на странице `/macros`.
- Редактирование во вкладке SD **не** пишет обратно в web-chat; для master-копии используйте `/macros` и повторный Import.

| Симптом | Решение |
|---------|---------|
| Import: HTTP 401 | Проверить trusted internal: SD IP в `SD_WEBUI_URL` / `TRUSTED_INTERNAL_IPS` |
| Import: connection refused | URL web-chat, firewall LAN |
| Import: getaddrinfo failed | SD-хост не разрешает имя. Использовать доступный LAN URL `http://192.168.88.38:8090`; явный URL Character Aliases перекрывает корректный URL Bridge |
| Autocomplete пустой | Import или добавить алиас вручную; F12 → `[character-aliases]` |
| `file=` / reload → 503 `status:"sleeping"` | JS один раз `POST /daemon/wake` + `/daemon/wait`, затем один `reloadAliases()` — без цикла retry |
| `@alias` не разворачивается при Generate | Settings → Expand @alias enabled; проверить `aliases.json` |
| `RuntimeError: Cannot add middleware after an application has started` | Известная гонка ReForge с флагом `--api`; UI работает, REST `/sdapi/v1/` может не подняться. Не связано с character-aliases (расширение не регистрирует FastAPI) |

## Совместимость Forge Neo / ReForge

- `OptionInfo(..., section=...)` — без `.section()` chaining
- Aliases JSON грузятся один раз на `onUiLoaded` и по кнопкам Import/Save (`characterAliasesReloadList`)
- `onUiUpdate` только переподключает autocomplete к prompt textarea (без повторного fetch JSON)
- Скрипт раскрытия зарегистрирован через `scripts.AlwaysVisible` с пустым `ui()`: иначе Forge не вызовет `process()`.
- Поиск prompt использует стабильные ID без предположений о вложенности `label`; LoRA-теги в подсказках выводятся как текст.
- Приёмка2026-11-28: [036](../../specs/036-alias-sd-sync/acceptance.md).
