"""Тесты API журнала."""

from __future__ import annotations

from httpx import AsyncClient

from app.logging_buffer import clear_log_buffer, get_log_lines


async def test_logs_list_and_clear(admin_client: AsyncClient) -> None:
    clear_log_buffer()
    assert get_log_lines() == []

    r = await admin_client.get("/api/logs")
    assert r.status_code == 200
    assert "lines" in r.json()

    d = await admin_client.delete("/api/logs")
    assert d.status_code == 204


async def test_logs_require_admin(client: AsyncClient) -> None:
    assert (await client.get("/api/logs")).status_code == 503
    assert (await client.delete("/api/logs")).status_code == 503
