"""Проверяет, что пример окружения покрывает настройки приложения."""

from __future__ import annotations

import re
from pathlib import Path

from app.config import Settings


def test_env_example_lists_every_settings_field() -> None:
    env_example = Path(__file__).resolve().parents[1] / ".env.example"
    configured = set(
        re.findall(r"^([A-Z][A-Z0-9_]*)=", env_example.read_text(encoding="utf-8"), re.MULTILINE)
    )
    missing = sorted(name for name in Settings.model_fields if name.upper() not in configured)

    assert not missing, f"Settings fields missing from .env.example: {missing}"
