"""Прогрев и готовность SD checkpoint."""

from __future__ import annotations

from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import AsyncClient, Request, Response

from app.config import settings
from app.integrations.sd_backend import SdBackendProfile
from app.integrations.sd_warmup import (
    READY_CACHE_TTL_SEC,
    invalidate_sd_ready_cache,
    mark_sd_ready,
    parse_sd_error_body,
    run_sd_warmup_load,
    sd_ready_cached,
)


def _profile(*, flavor: str, checkpoint: str = "model.safetensors") -> SdBackendProfile:
    return SdBackendProfile(
        flavor=flavor,  # type: ignore[arg-type]
        version=flavor,
        preset="anima" if flavor == "neo" else "other",
        checkpoint=checkpoint,
        supports_reload_checkpoint=(flavor != "neo"),
    )


def test_parse_sd_error_body_json() -> None:
    class FakeResp:
        status_code = 500
        text = ""

        @staticmethod
        def json() -> dict:
            return {"errors": "cuda/cpu mismatch"}

    assert "cuda" in parse_sd_error_body(FakeResp())


def test_sd_ready_cache_ttl() -> None:
    invalidate_sd_ready_cache()
    mark_sd_ready("http://sd.test", "model.safetensors", ttl_sec=READY_CACHE_TTL_SEC)
    assert sd_ready_cached("http://sd.test", "model.safetensors") is True
    assert sd_ready_cached("http://sd.test", "other.safetensors") is False
    invalidate_sd_ready_cache("http://sd.test")
    assert sd_ready_cached("http://sd.test", "model.safetensors") is False


@pytest.mark.asyncio
async def test_sd_ready_endpoint_cached(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _selected(*_args: object, **_kwargs: object) -> str:
        return "cached.ckpt"

    monkeypatch.setattr(
        "app.api.config_api.fetch_sd_selected_checkpoint",
        _selected,
    )
    base_url = settings.sd_webui_url
    mark_sd_ready(base_url, "cached.ckpt")
    response = await client.get(
        "/api/config/sd-ready",
        params={"sd_webui_url": base_url},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["ready"] is True
    invalidate_sd_ready_cache(base_url)


@pytest.mark.asyncio
async def test_run_sd_warmup_load_reload_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Classic: options + reload-checkpoint, без txt2img."""
    calls: list[str] = []
    invalidate_sd_ready_cache("http://sd.test")

    class FakeClient:
        async def post(self, url: str, **kwargs: object) -> object:
            calls.append(url)
            return type("R", (), {"raise_for_status": lambda self: None})()

    async def _fetch(*_a: object, **_k: object) -> str:
        return "model.safetensors"

    monkeypatch.setattr(
        "app.integrations.sd_warmup.detect_sd_backend_async",
        AsyncMock(return_value=_profile(flavor="classic")),
    )
    monkeypatch.setattr(
        "app.integrations.sd_warmup.fetch_sd_selected_checkpoint",
        _fetch,
    )
    client = FakeClient()
    await run_sd_warmup_load(
        client,  # type: ignore[arg-type]
        "http://sd.test",
        None,
        checkpoint="model.safetensors",
    )
    assert any("options" in u for u in calls)
    assert any("reload-checkpoint" in u for u in calls)
    assert not any("txt2img" in u for u in calls)
    assert sd_ready_cached("http://sd.test", "model.safetensors")
    invalidate_sd_ready_cache("http://sd.test")


@pytest.mark.asyncio
async def test_run_sd_warmup_load_neo_skips_reload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Neo: reload-checkpoint не вызывается; mark_sd_ready по selected из options."""
    calls: list[str] = []
    selected = "animaOfficial_preview3Base.safetensors [14fffe8ad5]"
    invalidate_sd_ready_cache("http://sd.test")

    class FakeClient:
        async def post(self, url: str, **kwargs: object) -> object:
            calls.append(url)
            return type("R", (), {"raise_for_status": lambda self: None})()

        async def get(self, url: str, **kwargs: object) -> object:
            calls.append(url)
            return type(
                "R",
                (),
                {
                    "raise_for_status": lambda self: None,
                    "json": lambda self: {"sd_model_checkpoint": selected},
                },
            )()

    monkeypatch.setattr(
        "app.integrations.sd_warmup.detect_sd_backend_async",
        AsyncMock(return_value=_profile(flavor="neo", checkpoint=selected)),
    )
    client = FakeClient()
    await run_sd_warmup_load(
        client,  # type: ignore[arg-type]
        "http://sd.test",
        None,
        checkpoint=selected,
    )
    assert any("options" in u for u in calls)
    assert not any("reload-checkpoint" in u for u in calls)
    assert sd_ready_cached("http://sd.test", selected)
    invalidate_sd_ready_cache("http://sd.test")


@pytest.mark.asyncio
async def test_neo_reload_404_not_sd_not_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """404 на reload не даёт RuntimeError/502, если options вернул checkpoint (neo)."""
    selected = "animaOfficial_preview3Base.safetensors [14fffe8ad5]"
    calls: list[str] = []
    invalidate_sd_ready_cache("http://sd.test")

    class FakeClient:
        async def post(self, url: str, **kwargs: object) -> httpx.Response:
            calls.append(url)
            if "reload-checkpoint" in url:
                req = Request("POST", url)
                return Response(404, request=req, text="Not Found")
            req = Request("POST", url)
            return Response(200, request=req, json={})

        async def get(self, url: str, **kwargs: object) -> httpx.Response:
            calls.append(url)
            req = Request("GET", url)
            return Response(
                200,
                request=req,
                json={"sd_model_checkpoint": selected},
            )

    monkeypatch.setattr(
        "app.integrations.sd_warmup.detect_sd_backend_async",
        AsyncMock(return_value=_profile(flavor="neo", checkpoint=selected)),
    )
    client = FakeClient()
    # Не должно поднять RuntimeError «SD не готов» из‑за 404 reload.
    await run_sd_warmup_load(
        client,  # type: ignore[arg-type]
        "http://sd.test",
        None,
        checkpoint=selected,
        apply_checkpoint=True,
    )
    assert not any("reload-checkpoint" in u for u in calls)
    assert sd_ready_cached("http://sd.test", selected)
    invalidate_sd_ready_cache("http://sd.test")
