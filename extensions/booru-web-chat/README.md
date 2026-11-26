# Booru → web-chat

Chrome-расширение (MV3): на post-странице booru копирует теги в буфер и создаёт новую беседу в [web-chat](../../) с изображением поста (если есть) и тегами в поле composer.

Версия: **1.0.4**

Поддерживаемые сайты: **e621**, **e926**, **rule34.xxx**, **derpibooru**, **tantabus.ai**, **reddit.com**, **civitai.com** / **civitai.red**.

## Что делает кнопка

1. Извлекает теги (или prompt + negative для civitai) → копирует в буфер обмена.
2. Собирает упорядоченный список кандидатов URL (`imageCandidates`): site-specific full/large → sample → poster/`og:image` (видео-файлы отбрасываются).
3. Для каждого кандидата:
   - скачивает через **service worker** (host permissions + DNR Referer), при сбое — через **tab fetch** с `credentials: 'include'` (CF cookies);
   - при необходимости даунскейлит на клиенте до лимита `16_777_216` px (как на сервере);
   - шлёт multipart на `POST /api/conversations/from-image`;
   - при HTTP 415 / ошибке — следующий кандидат.
4. Если все кандидаты исчерпаны — `POST /api/conversations` (только теги) + жёлтый badge `img!` с причиной в tooltip.
5. Всегда открывает чат (`/?conv=…`) после успешного создания (и с cookie, и без).

Backend **не меняется**. Лимит пикселей обходится даунскейлом в расширении.

**Подробная документация API:** [`API.md`](API.md).

## Установка

```bash
cd extensions/booru-web-chat
npm install
npm run prepare   # icons + dist/inject.js
```

В Chrome: **Extensions → Load unpacked** → папка
`D:\Documents\apps\extension\booru-web-chat` (локальная копия для Chrome).
Исходники после правок на сервере лежат на
`V:\files\temp\extensions-web-chat\booru-web-chat` (mount `pve-web-chat.38`).
После обновления — **обязательный деплой V: → D:** (см. ниже) и **Reload**; версия должна быть **1.0.4**.

## Деплой в Chrome (V: → D:)

| Путь | Роль |
|------|------|
| `V:\files\temp\extensions-web-chat\booru-web-chat` | Рабочая копия / mount с сервера (править и собирать здесь) |
| `D:\Documents\apps\extension\booru-web-chat` | Папка **Load unpacked** в Chrome |

**Необходимо** копировать на D: после каждого `npm run build` / правки `manifest` / `rules.json` / `src` / `dist`, иначе Chrome продолжит грузить старую версию.

Если оба пути доступны (Windows + смонтированный V:):

```powershell
cd V:\files\temp\extensions-web-chat\booru-web-chat
.\scripts\deploy-to-chrome.ps1
```

Скрипт:
- проверяет наличие Source и Dest; если чего-то нет — **SKIP** (exit 0), без ошибки;
- копирует расширение через `robocopy` (без `node_modules`, `refs`, `.git`);
- требует уже собранный `dist\inject.js`.

Затем: `chrome://extensions` → Reload у «Booru → web-chat».

Проверка без копирования: `.\scripts\deploy-to-chrome.ps1 -WhatIf`.

## Настройка

1. ПКМ по иконке → **Options**.
2. Укажите **web-chat base URL**. LAN-имя: `http://chat.reembow.home` (NPM). Прямой IP: `http://192.168.88.38:8090`. Войти нужно на **тот же** origin.
3. **preset slug** — обычно `img2img`.

## Авторизация

На стенде с `AUTH_ENABLED=true` нужно **войти в web-chat в том же браузере и по тому же URL**, что в Options. API всегда уходит из вкладки этого origin (`credentials: 'include'`). Cookie с `http://192.168.88.38:8090` не действует на `http://chat.reembow.home` и наоборот.

## Разработка

```bash
npm test          # vitest (refs/ в репозитории расширения)
npm run build     # пересобрать dist/inject.js
```

После правок `src/inject.js` / extractors обязателен `npm run build`.

## Troubleshooting

| Симптом | Что проверить |
|---------|----------------|
| Badge `!` (красный) | Страница не post-view / нет тегов / полный сбой создания |
| Badge `img!` (жёлтый) | Беседа создана только с тегами; hover title — причина (403, CORS, лимит пикселей) |
| Video-пост без вложения | Нормально без poster/og:image — уйдут только теги |
| HTTP 401 / Not logged in | Войдите на **тот же URL**, что в Options (`chat.reembow.home` ≠ `.38:8090`); Reload |
| HTTP 415 / лимит пикселей | 1.0.4 даунскейлит и пробует меньший кандидат (`large`/`sample`); смотрите journalctl |
| HTTP 403 / Cloudflare (rule34) | Tab-fetch + DNR ACAO на `wimg.rule34.xxx`; иначе sample или tags-only |
| CORS (tantabus CDN) | SW-fetch с host_permissions; DNR ACAO как запасной путь |
| civitai без картинки | Нужен `image.civitai.com` (не `api/og`); host permissions для civitai |
| Чат не открывается | Должен открываться всегда после 201; host permission для URL web-chat |
| Журнал ошибок | `chrome.storage.local` → ключ `booruWebChatErrors` (последние 20) |

## E2E после Reload 1.0.4

| Кейс | Ожидание |
|------|----------|
| derpibooru `images/3898214` | `from-image → 201`, attachment (~large), теги; **без 415** в journalctl |
| rule34 post `18785858` | full из og, иначе sample; attachment + теги |
| tantabus `images/92541` | attachment large + теги |
| reddit (image post) | `i.redd.it` + title/subreddit |
| civitai `images/106846793` | `original=true` + prompt/`Negative prompt` |
| e621 | smoke; баг → отдельная задача |
| битый URL / полный fail картинки | жёлтый `img!`, чат с тегами открылся |
