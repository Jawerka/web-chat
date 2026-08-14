# Контракт медиа и SD (as-is)

## Раздача

| Путь | Кто | Примечание |
|------|-----|------------|
| `GET /media/asset/{id}` | браузер | сессия / владелец |
| `GET /media/asset/{id}/llm` | LLM | trusted internal, JPEG/PNG |
| `GET /media/asset/{id}/thumb` | UI | превью |
| `GET /media/asset/{id}/preview` | UI | |
| `GET /media/uploads/{attachment_id}/{filename}` | документы | |
| `GET /media/generated/{filename}` | legacy disk | |

## Галерея

- `GET /gallery`, `GET /api/gallery`, favorite, cleanup-orphans, delete all/db/disk
- `GET /gallery/uploads`, `GET/POST /api/gallery/uploads`, reorder, favorite, promote

## Мосты

- `POST /api/sd-bridge/import` → SD extension `/web-chat-bridge/`
- `POST /api/conversations/from-image` → новая беседа + composer draft
- Chrome `extensions/booru-web-chat/` → from-image

## SD

- `SD_WEBUI_URL` txt2img/img2img/upscale `/sdapi/v1/*`
- Progress: `/sdapi/v1/progress` → WS `progress` если `SD_PREVIEW_ENABLED`
- Клиентский `:7860` может быть sleep-proxy; WebUI на `127.0.0.1:7861` на хосте SD
