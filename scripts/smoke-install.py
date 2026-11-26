"""Smoke чистой установки: временная БД, миграции, импорт и HTTP без моделей."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
from urllib.parse import urlparse
import tempfile


def validate_target(url: str) -> None:
    """Запретить рабочую БД до импорта приложения."""
    if (Path.cwd() / ".env").exists():
        raise RuntimeError("Smoke требует отдельной копии без .env")
    parsed = urlparse(url)
    if parsed.scheme.startswith("postgresql"):
        if parsed.hostname not in (None, "localhost", "127.0.0.1"):
            raise RuntimeError("Smoke требует локальную тестовую PostgreSQL")
        if not parsed.path.removeprefix("/").startswith("web_chat_audit_smoke_"):
            raise RuntimeError("Smoke разрешён только на отдельной audit_smoke БД")
    elif url.startswith("sqlite+aiosqlite:///"):
        path = Path(url.removeprefix("sqlite+aiosqlite:///")).resolve()
        if not path.is_relative_to(Path(tempfile.gettempdir()).resolve()):
            raise RuntimeError("Smoke требует временную SQLite")
    else:
        raise RuntimeError("Неподдерживаемый smoke backend")


async def main() -> None:
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import text
    from app.db import session
    from app.main import create_app

    try:
        await session.init_db()
        async with session.async_session_factory() as db:
            assert (await db.execute(text("SELECT count(*) FROM presets"))).scalar() > 0
        # Без lifespan/background: init_db проверен, реальных вызовов LLM/SD нет.
        app = create_app()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/")).status_code == 200
            assert (await client.get("/api/presets")).status_code == 200
        print("Smoke OK: import, migrations, presets, HTTP; no LLM/SD calls")
    finally:
        await session.dispose_database()


if __name__ == "__main__":
    validate_target(os.environ["DATABASE_URL"])
    os.environ["WEB_CHAT_DISABLE_LOG_FILE"] = "1"
    asyncio.run(main())
