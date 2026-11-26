"""Юнит-тесты health_service._probe_sd (Forge Neo selected checkpoint)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import Request, Response

from app.integrations.sd_backend import SdBackendProfile, invalidate_sd_backend_cache
from app.services.health_service import _probe_sd

SELECTED = "animaOfficial_preview3Base.safetensors [14fffe8ad5]"
WRONG_FIRST = "other_unrelated_model.safetensors [deadbeef]"


class _FakeAsyncClient:
    """Мок httpx.AsyncClient: маршрутизация по суффиксу URL."""

    def __init__(
        self,
        *,
        models: list[dict] | None = None,
        options: dict | None = None,
        progress: dict | None = None,
        sysinfo_status: int = 200,
        models_status: int = 200,
        **_timeout: object,
    ) -> None:
        self._models = models if models is not None else [{"title": WRONG_FIRST}]
        self._options = options if options is not None else {
            "sd_model_checkpoint": SELECTED,
        }
        self._progress = progress if progress is not None else {
            "progress": 0,
            "state": {"job_count": 0},
        }
        self._sysinfo_status = sysinfo_status
        self._models_status = models_status

    async def __aenter__(self) -> _FakeAsyncClient:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def get(self, url: str, **_kwargs: object) -> Response:
        req = Request("GET", url)
        if url.rstrip("/").endswith("/sdapi/v1/sd-models"):
            return Response(
                self._models_status,
                request=req,
                json=self._models if self._models_status == 200 else {"detail": "err"},
            )
        if url.rstrip("/").endswith("/sdapi/v1/options"):
            return Response(200, request=req, json=self._options)
        if url.rstrip("/").endswith("/sdapi/v1/progress"):
            return Response(200, request=req, json=self._progress)
        if url.rstrip("/").endswith("/internal/sysinfo"):
            return Response(
                self._sysinfo_status,
                request=req,
                json={"Version": "neo"} if self._sysinfo_status == 200 else {"detail": "err"},
            )
        return Response(404, request=req, text="not found")


@pytest.fixture(autouse=True)
def _sd_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.services.health_service.settings.sd_webui_url",
        "http://sd.test",
    )
    monkeypatch.setattr(
        "app.services.health_service.settings.sd_auth_user",
        "",
    )
    monkeypatch.setattr(
        "app.services.health_service.settings.sd_auth_pass",
        "",
    )
    invalidate_sd_backend_cache()


@pytest.mark.asyncio
async def test_probe_sd_detail_uses_selected_not_models0(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """detail/extra из selected options, не sd-models[0]; flavor=neo."""

    def _client(**kwargs: object) -> _FakeAsyncClient:
        return _FakeAsyncClient(**kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "AsyncClient", _client)
    monkeypatch.setattr(
        "app.integrations.sd_backend.detect_sd_backend_async",
        AsyncMock(
            return_value=SdBackendProfile(
                flavor="neo",
                version="neo",
                preset="anima",
                checkpoint=SELECTED,
                supports_reload_checkpoint=False,
            ),
        ),
    )

    probe = await _probe_sd()
    assert probe.status == "ok"
    assert SELECTED in probe.detail
    assert "neo" in probe.detail
    assert WRONG_FIRST not in probe.detail
    assert probe.extra.get("flavor") == "neo"
    assert probe.extra.get("checkpoint") == SELECTED
    assert probe.extra.get("checkpoints") == 1
    assert probe.extra.get("preset") == "anima"


@pytest.mark.asyncio
async def test_probe_sd_sysinfo_500_still_ok(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Падение sysinfo не делает status=unavailable при успешном sd-models."""

    def _client(**kwargs: object) -> _FakeAsyncClient:
        return _FakeAsyncClient(sysinfo_status=500, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "AsyncClient", _client)

    async def _detect_fallback(base_url: str) -> SdBackendProfile:
        # Как живой detect: sysinfo упал → fallback, checkpoint из options.
        return SdBackendProfile(
            flavor="classic",
            version="",
            preset="other",
            checkpoint=SELECTED,
            supports_reload_checkpoint=True,
        )

    monkeypatch.setattr(
        "app.integrations.sd_backend.detect_sd_backend_async",
        _detect_fallback,
    )

    probe = await _probe_sd()
    assert probe.status == "ok"
    assert probe.status != "unavailable"
    assert SELECTED in (probe.detail or probe.extra.get("checkpoint", ""))


@pytest.mark.asyncio
async def test_probe_llm_keeps_api_available_on_configured_alias_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services.health_service import _probe_llm

    class FakeClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *_args):
            return None
        async def get(self, url: str, **_kwargs):
            return Response(
                200,
                request=Request("GET", url),
                json={"data": [{"id": "api-model"}]},
            )

    monkeypatch.setattr(httpx, "AsyncClient", lambda **_kwargs: FakeClient())
    monkeypatch.setattr("app.services.health_service.settings.llm_model", "configured-alias")
    probe = await _probe_llm()
    assert probe.status == "ok"
    assert probe.extra["model_matches"] is False
    assert "alias" in probe.detail


@pytest.mark.asyncio
async def test_probe_llm_auto_selection_has_no_false_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services.health_service import _probe_llm

    class FakeClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *_args):
            return None
        async def get(self, url: str, **_kwargs):
            return Response(
                200,
                request=Request("GET", url),
                json={"data": [{"id": "api-model"}]},
            )

    monkeypatch.setattr(httpx, "AsyncClient", lambda **_kwargs: FakeClient())
    monkeypatch.setattr("app.services.health_service.settings.llm_model", "")
    probe = await _probe_llm()
    assert probe.status == "ok"
    assert probe.extra["model_matches"] is None
