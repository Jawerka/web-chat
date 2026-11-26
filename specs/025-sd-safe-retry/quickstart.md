# Quickstart: sd-safe-retry

Run in the isolated staging copy as `nobody`, temporary SQLite, with external network disabled:

- `ruff check app/integrations/sd_http.py tests/test_sd_http.py`
- `pytest -q tests/test_sd_http.py tests/test_img2img_batch.py`

Results on 2026-10-22: Ruff clean; **8 passed**. The ReadTimeout mock made exactly one POST; ConnectTimeout retained bounded retry; existing img2img callback tests passed, including per-variant persistence. No live SD request was made.

C12, backup/rollback, package 14, and controlled release completed 2026-10-22. No live ambiguous-timeout was induced against SD.
