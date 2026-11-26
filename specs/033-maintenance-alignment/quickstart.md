# Приёмка

В отдельной копии без .env: ruff check app tests; pytest -m "not live and not load".
Отдельный PostgreSQL: tests/test_alembic_migrations.py и MCP acceptance.
Node: tests/js/*.test.mjs; расширение: npm ci, npm test, npm run build.
UI: проверка 032 на отдельном mock экземпляре.
Production: ./restart.sh status, ./restart.sh, /api/health; сверить model_matches,
workers и отсутствие failed units. Исходники/index/.env доступны в rollback archive.
