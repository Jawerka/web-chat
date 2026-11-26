"""Проверка запрета production до импорта app и выбора временной БД."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.bootstrap import is_temporary_sqlite_url


@pytest.mark.parametrize("url", [
    "postgresql+asyncpg://user:secret@127.0.0.1/web_chat",
    "sqlite+aiosqlite:////root/web-chat/data/db/web_chat.sqlite",
    "sqlite+aiosqlite:///./data/db/web_chat.sqlite",
])
def test_bootstrap_refuses_production_before_app_import(url):
    env = dict(os.environ, DATABASE_URL=url, WEB_CHAT_TEST_CLEANUP_LIVE="1",
               WEB_CHAT_TEST_ALLOW_PUBLIC_CLEANUP="1")
    result = subprocess.run([sys.executable, "-c",
        "import sys; from tests.bootstrap import prepare_test_environment; "
        "prepare_test_environment(); assert 'app' not in sys.modules"],
        env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "pytest отказался" in result.stderr
    assert "secret" not in result.stderr


def test_initial_engine_is_temporary():
    result = subprocess.run([sys.executable, "-c",
        "from tests.bootstrap import prepare_test_environment, is_temporary_sqlite_url; "
        "prepare_test_environment(); from app.db import session; "
        "assert is_temporary_sqlite_url(str(session.engine.url))"],
        capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_safe_fixture_url(tmp_path):
    assert is_temporary_sqlite_url("sqlite+aiosqlite:///" + str(tmp_path / "test.sqlite"))


def test_bootstrap_refuses_dotenv(tmp_path):
    (tmp_path / ".env").write_text("DATABASE_URL=do-not-use")
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
    result = subprocess.run([sys.executable, "-c",
        "from tests.bootstrap import prepare_test_environment; prepare_test_environment()"],
        cwd=tmp_path, env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "без .env" in result.stderr
