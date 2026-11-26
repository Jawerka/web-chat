"""Изоляция тестового процесса до первого импорта приложения."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from urllib.parse import unquote

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PRODUCTION_DATABASE_URL = os.environ.get("DATABASE_URL") or (
    "sqlite+aiosqlite:///" + str(PROJECT_ROOT / "data/db/web_chat.sqlite")
)


def is_temporary_sqlite_url(url: str) -> bool:
    """Разрешить SQLite только в системном временном каталоге вне данных проекта."""
    prefix = "sqlite+aiosqlite:///"
    if not url.startswith(prefix):
        return False
    raw = url[len(prefix):].split("?", 1)[0]
    if not raw or raw == ":memory:":
        return False
    path = Path(unquote(raw)).resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    project_data = (PROJECT_ROOT / "data").resolve()
    return path.is_relative_to(temp) and not path.is_relative_to(project_data)


def prepare_test_environment() -> str:
    """Отказаться от production-каталога/URL; затем выбрать временную БД."""
    if (PROJECT_ROOT / ".env").exists() or (Path.cwd() / ".env").exists():
        raise RuntimeError("pytest требует отдельной копии проекта без .env")
    supplied = os.environ.get("DATABASE_URL", "").strip()
    if supplied and not is_temporary_sqlite_url(supplied):
        raise RuntimeError("pytest отказался от невременной БД; используйте отдельную копию")
    if supplied:
        url = supplied
    else:
        directory = Path(tempfile.mkdtemp(prefix="web-chat-pytest-"))
        url = "sqlite+aiosqlite:///" + str(directory / "bootstrap.sqlite")
    os.environ["DATABASE_URL"] = url
    os.environ["WEB_CHAT_DISABLE_LOG_FILE"] = "1"
    return url
