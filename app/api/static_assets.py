"""Ревизия /static для query ``?v=`` в шаблонах."""

from __future__ import annotations

from pathlib import Path

from fastapi.templating import Jinja2Templates

_STATIC_ROOT = Path(__file__).resolve().parents[2] / "static"


def _static_tree_revision(root: Path = _STATIC_ROOT) -> str:
    latest = 0
    for path in root.rglob("*"):
        try:
            if path.is_file():
                latest = max(latest, int(path.stat().st_mtime))
        except OSError:
            continue
    return str(latest) if latest else "0"


STATIC_ASSET_REV = _static_tree_revision()


def register_asset_rev(templates: Jinja2Templates) -> Jinja2Templates:
    """Добавить ``asset_rev`` в глобальные переменные шаблонов."""
    templates.env.globals["asset_rev"] = STATIC_ASSET_REV
    return templates
