# Data model: 003-media-and-sd

## MediaAsset

- `id`, `conversation_id`, `mime_type`, `data`, `thumb_data`, `llm_data`
- `gallery_kind`: `generation` | `upload` | `chat`
- `owner_user_id`, `encryption_version`
- `sd_prompt`, `sd_negative`, `sd_params`
- `gallery_sort_order` для загрузок

## MediaFavorite

- `user_id`, `media_source`, `media_id`

## Attachment

- файлы на диске `data/uploads/` (документы); image/* может жить в MediaAsset

## Инварианты

- generated ingest → MediaAsset `gallery_kind=generation`
- uploads gallery ≠ chat attachments автоматически
