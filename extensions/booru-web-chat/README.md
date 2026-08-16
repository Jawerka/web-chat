# Booru → web-chat

Chrome-расширение (MV3): на post-странице booru копирует теги в буфер и создаёт новую беседу в [web-chat](../../) с изображением поста (если есть) и тегами в поле composer.

Поддерживаемые сайты: **e621**, **e926**, **rule34.xxx**, **derpibooru**, **reddit.com**.

## Что делает кнопка

1. Извлекает теги (как [tag-copy](../../tag-copy/)) → копирует в буфер обмена.
2. Берёт статическое изображение поста: `#image` / `#image-display`, иначе `video[poster]`, `og:image`, `link[rel=image_src]` (URL `.mp4`/`.webm` не используются).
3. Если превью есть — скачивает его **в контексте вкладки booru** и шлёт multipart на `POST /api/conversations/from-image`.
4. Если превью нет или скачивание не удалось — создаёт беседу только с тегами через `POST /api/conversations` (composer draft, без вложения).
5. Открывает новый чат (`/?conv=…`) с пресетом из Options (по умолчанию `img2img`).

Backend **не меняется** — те же endpoint, что UI галереи / создание беседы ([`gallery-common.js`](../../static/js/gallery-common.js), [`app/api/conversations.py`](../../app/api/conversations.py)).

**Подробная документация API:** [`API.md`](API.md) — контракт web-chat, auth, multipart, tags-only, extractors, curl, чеклист доработки.

## Установка

```bash
cd extensions/booru-web-chat
npm install
npm run prepare   # icons + dist/inject.js
```

В Chrome: **Extensions → Load unpacked** → выберите папку `extensions/booru-web-chat`.

## Настройка

1. ПКМ по иконке → **Options**.
2. Укажите **web-chat base URL** (по умолчанию `http://192.168.88.44:8090`).
3. **preset slug** — обычно `img2img`.

## Авторизация

На стенде с `AUTH_ENABLED=true` нужно **войти в web-chat в том же браузере** до использования расширения. Cookie `webchat_session` (SameSite=Lax) не отправляется автоматически из service worker расширения — расширение читает её через `chrome.cookies` и передаёт в запросе.

## API

Кратко: при картинке — multipart `POST /api/conversations/from-image`; без картинки — JSON `POST /api/conversations` с `text` / `preset_slug`. Cookie `webchat_session` через `chrome.cookies`.

Полное описание — **[API.md](API.md)**.

## Разработка

```bash
npm test          # vitest (ref HTML из tag-copy/ref)
npm run build     # пересобрать dist/inject.js
```

## Troubleshooting

| Симптом | Что проверить |
|---------|----------------|
| Badge `!` | Страница не post-view или нет тегов |
| Video-пост без вложения | Нормально, если нет poster/og:image — уйдут только теги |
| HTTP 401 / Not logged in | Войдите в web-chat; перезагрузите расширение после обновления |
| HTTP 403 на image | Обновите расширение до 1.0.2+ (скачивание в tab context) |
| Новая вкладка не открывается | Host permission для URL web-chat в Options |
