# Browser & SD extensions

Внешние расширения для web-chat — **не** часть Python-процесса на `:8090`. Устанавливаются отдельно на рабочую станцию оператора или на хост SD WebUI.

| Каталог | Где ставится | Назначение |
|---------|--------------|------------|
| [`booru-web-chat/`](booru-web-chat/) | Chrome (Load unpacked) | Post-страницы booru/reddit → теги + картинка в **новый чат** web-chat |
| [`sd-webui-web-chat-bridge/`](sd-webui-web-chat-bridge/) | SD WebUI `extensions/` на `.52` | Галерея web-chat → **img2img** в SD (очередь push) |
| [`sd-webui-character-aliases/`](sd-webui-character-aliases/) | SD WebUI `extensions/` на `.52` | `@alias` в positive prompt: import из web-chat, autocomplete, подстановка тегов |

## Sleep daemon (SD Gradio)

Канонический клиентский URL: **`http://<host>:7860`** (reverse proxy sleep daemon).  
WebUI слушает **`127.0.0.1:7861`** и не является LAN-endpoint. Порт **17860** не используется — только `/daemon/*` на 7860.

Фоновые poll'ы расширений при сне получают **503** `{"status":"sleeping",...}` (fast-fail, без auto-wake). Нужно:

- `GET /daemon/status` → upstream только при `status === "active"`
- при **404** на `/daemon/status` (нет sleep daemon) — расширения стартуют poll сразу
- один `POST /daemon/wake`, затем `GET /daemon/wait?timeout=90` (или status poll ≥2 с)
- backoff ≥ `retry_after_ms` / `Retry-After`; не путать 404 bridge API со sleep

Подробнее: READMEs bridge и character-aliases; эталон контракта на SD: `reforge/webui-daemon/docs/EXTENSIONS-DAEMON.md`.

## Связь с API web-chat

| Сценарий | Endpoint web-chat | Клиент |
|----------|-------------------|--------|
| Booru → новый чат | `POST /api/conversations/from-image` | [`booru-web-chat`](booru-web-chat/API.md) |
| Галерея → SD img2img | `POST /api/sd-bridge/import` | [`gallery-sd-bridge.js`](../static/js/gallery-sd-bridge.js) + SD extension |
| SD → @alias import | `GET /api/prompt-macros` | [`sd-webui-character-aliases`](sd-webui-character-aliases/README.md) |

Подробнее:

- [`docs/API-FROM-IMAGE.md`](../docs/API-FROM-IMAGE.md) — контракт `from-image` (JSON + multipart)
- [`booru-web-chat/API.md`](booru-web-chat/API.md) — вызов из Chrome MV3 (cookie, tab-fetch, multipart)
- [`sd-webui-web-chat-bridge/README.md`](sd-webui-web-chat-bridge/README.md) — установка на SD, `/web-chat-bridge/push`

## Деплой SD-расширений (этот хост)

Исходники в репозитории web-chat; живой Gradio `extensions/` на **`192.168.88.52`** доступен с этого хоста через CIFS + bind.

| Path | Role |
|------|------|
| `/root/web-chat/extensions/sd-webui-*` | Source of truth (этот репозиторий) |
| `//192.168.88.52/AI` → `/root/reforge-mount` | CIFS share (дерево AI) |
| `/root/reforge-ext` | **Bind** of `/root/reforge-mount/reforge/webui/extensions` — live Gradio `extensions/` на `.52` |
| [`scripts/mount-reforge-ext.sh`](../scripts/mount-reforge-ext.sh) | Mount CIFS + bind, если ещё не смонтировано |

`/root/reforge-mount/reforge/webui/extensions/` — то же дерево, что `/root/reforge-ext/`; для sync предпочитать **`/root/reforge-ext`**.

```bash
cd /root/web-chat
./scripts/mount-reforge-ext.sh
rsync -a --delete \
  --exclude data/ --exclude __pycache__/ --exclude '*.pyc' --exclude .git/ \
  extensions/sd-webui-web-chat-bridge/ /root/reforge-ext/sd-webui-web-chat-bridge/
rsync -a --delete \
  --exclude data/ --exclude __pycache__/ --exclude '*.pyc' --exclude .git/ \
  extensions/sd-webui-character-aliases/ /root/reforge-ext/sd-webui-character-aliases/
# JS-only: hard refresh вкладки Gradio (Ctrl+Shift+R).
# Изменения Python: Apply and restart UI в WebUI.
```

`--exclude data/` важен для character-aliases: не затирать локальный `aliases.json` на `.52`.

## Быстрый старт

**Booru → web-chat**

```bash
cd extensions/booru-web-chat && npm install && npm run prepare
# Chrome → Extensions → Load unpacked → эта папка
# Войти в web-chat в том же браузере; Options → base URL
```

**Gallery → SD / Character Aliases**

См. [Деплой SD-расширений](#деплой-sd-расширений-этот-хост) выше, либо вручную на `.52`:

```bash
# на хосте SD (.52), в каталог extensions WebUI:
cp -r /path/to/web-chat/extensions/sd-webui-web-chat-bridge .
ln -s /path/to/web-chat/extensions/sd-webui-character-aliases sd-webui-character-aliases
# Restart WebUI; Settings → URL web-chat; Character Aliases → Import
```
