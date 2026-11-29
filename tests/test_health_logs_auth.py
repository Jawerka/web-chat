"""Полный журнал требует сессии, общая диагностика публична (015/US3)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.config import settings
from app.db import session as db_session
from app.db.models import UserRole
from app.db.repositories import UserRepository
from app.security.passwords import LEGACY_HEADER_PASSWORD_HASH
from app.security.session_tokens import create_session_token


@pytest.mark.parametrize(
    "credential", ["missing", "invalid", "expired", "inactive", "valid", "disabled"]
)
async def test_health_logs_auth_preserves_public_health(client, monkeypatch, credential):
    from app.api import health

    async with db_session.async_session_factory() as session:
        user = await UserRepository(session).create_user(
            login="audit-reader",
            display_name="audit-reader",
            password_hash=LEGACY_HEADER_PASSWORD_HASH,
            role=UserRole.ADMIN if credential == "valid" else UserRole.USER,
        )
        user.is_active = credential != "inactive"
        await session.commit()
        uid = user.id
    monkeypatch.setattr(settings, "auth_enabled", credential != "disabled")
    monkeypatch.setattr(settings, "auth_secret", "audit-test-secret-for-sessions-32chars")
    headers = {}
    if credential == "invalid":
        headers["Cookie"] = "webchat_session=invalid"
    elif credential in ["expired", "inactive", "valid"]:
        headers["Cookie"] = "webchat_session=" + create_session_token(
            user_id=uid, secret=settings.auth_secret
        )
    if credential == "expired":
        monkeypatch.setattr(settings, "auth_session_max_age_sec", -1)
    collect = Mock(return_value={"lines": ["audit-private-log"]})
    monkeypatch.setattr(health, "collect_aggregate_logs", collect)
    monkeypatch.setattr(
        health,
        "build_health_report",
        AsyncMock(
            return_value=SimpleNamespace(
                model_dump=lambda: {"status": "ok", "llm": "ok", "sd": "ok"}
            )
        ),
    )

    response = await client.get("/api/health/logs", headers=headers)
    if credential == "valid":
        assert response.status_code == 200
        assert response.json() == {"lines": ["audit-private-log"]}
        collect.assert_called_once()
    elif credential == "disabled":
        assert response.status_code == 503
        collect.assert_not_called()
    else:
        assert response.status_code == 401
        assert "audit-private-log" not in response.text
        collect.assert_not_called()

    public = await client.get("/api/health")
    assert public.status_code == 200
    assert public.json()["status"] == "ok"
    assert "audit-private-log" not in public.text
