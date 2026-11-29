"""Регрессии конфигурации логов in-process MCP."""

from __future__ import annotations

import logging
import os

from app.integrations import mcp_server
from app.logging_setup import restore_logging


def test_mcp_does_not_replace_application_logging(monkeypatch) -> None:
    calls: list[tuple[tuple[object, ...], dict[str, object]]] = []

    def capture_run(*args: object, **kwargs: object) -> None:
        calls.append((args, kwargs))

    monkeypatch.setattr(mcp_server.mcp, "run", capture_run)
    old_port = os.environ.get("FASTMCP_PORT")
    try:
        mcp_server._run_mcp()
    finally:
        if old_port is None:
            os.environ.pop("FASTMCP_PORT", None)
        else:
            os.environ["FASTMCP_PORT"] = old_port

    assert len(calls) == 1
    kwargs = calls[0][1]
    assert kwargs["transport"] == "streamable-http"
    assert kwargs["uvicorn_config"] == {"log_config": None}


def test_application_logging_is_restored_after_root_reconfiguration() -> None:
    root = logging.getLogger()
    app_logger = logging.getLogger("app")
    child_logger = logging.getLogger("app.tests.logging_restore")
    expected_handlers = tuple(app_logger.handlers)
    original_root_handlers = tuple(root.handlers)
    original_root_level = root.level
    original_root_disabled = root.disabled
    original_child_level = child_logger.level
    original_child_disabled = child_logger.disabled
    try:
        root.handlers.clear()
        root.setLevel(logging.WARNING)
        root.disabled = True
        app_logger.handlers.clear()
        app_logger.disabled = True
        child_logger.setLevel(logging.ERROR)
        child_logger.disabled = True

        restore_logging()

        assert tuple(root.handlers) == expected_handlers
        assert root.level == logging.INFO
        assert root.disabled is False
        assert tuple(app_logger.handlers) == expected_handlers
        assert app_logger.level == logging.INFO
        assert app_logger.disabled is False
        assert app_logger.propagate is False
        assert child_logger.level == logging.NOTSET
        assert child_logger.disabled is False
    finally:
        root.handlers[:] = original_root_handlers
        root.setLevel(original_root_level)
        root.disabled = original_root_disabled
        app_logger.handlers[:] = expected_handlers
        child_logger.setLevel(original_child_level)
        child_logger.disabled = original_child_disabled
