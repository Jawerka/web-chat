# Модель данных/API

- БД не меняется.
- `MediaAssetReadMetadata`: id, `gallery_kind`, `owner_user_id` (и только прочие access-policy поля при необходимости); BLOB поля не выбираются.
- `MediaAssetRepository.get_cached_llm_data` остаётся отдельным запросом за `llm_data,mime_type`; `get_source_data_for_llm` — только cache miss/invalid fallback.
- `LlmModelOut`/`LlmModelsOut` получают nullable/boolean `model_matches` и явный warning text при configured ID, отсутствующем в доступном списке. Auto-source или пустой список не дают отрицательного вывода.
- Health `ServiceProbe.extra` включает configured model, server model ids и match state; общий health status зависит от доступности API, не от несовпадения имён.
