# Исследование текущей реализации

- `MediaService.get_llm_bytes` вызывает `_asset_for_media_read`, который делает `get_by_id` и ORM загружает все BLOB колонки до чтения cache. Затем вызывается `get_cached_llm_data`; cache-hit test monkeypatch-ит `get_by_id` и падает.
- `assert_gallery_media_access` использует `owner_user_id`, `gallery_kind` и `id`; для trusted upload дополнительно проверяет attachment reference. Эти проверки можно выполнить по metadata-only объекту/DTO.
- Booru background и manifest, character aliases и `.env.example` содержат старые IP `.44`/`.41`; вкладка настроек расширения хранит собственный адрес, который должен иметь приоритет.
- `_probe_llm` считает API доступным, но сводит mismatch выбранного ID лишь к строке detail; config API уже отдаёт configured/resolved/source, а UI пишет resolved в поле. Нужен явный статус сравнения без изменения выбранного ID.
