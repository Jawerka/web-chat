"""Тесты детекта профиля SD WebUI (mock httpx, без :7860)."""

from __future__ import annotations

from typing import Any

import pytest

from app.integrations import sd_backend
from app.integrations.sd_backend import (
    detect_sd_backend,
    invalidate_sd_backend_cache,
)

BASE = "http://sd.test:7860"


class _FakeResponse:
    def __init__(self, status_code: int, payload: Any = None) -> None:
        self.status_code = status_code
        self._payload = payload if payload is not None else {}

    def json(self) -> Any:
        return self._payload


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    invalidate_sd_backend_cache()
    yield
    invalidate_sd_backend_cache()


def _install_client(
    monkeypatch: pytest.MonkeyPatch,
    handler,
) -> list[str]:
    """Подменить httpx.Client; handler(method, url) -> FakeResponse. Возвращает список URL."""
    calls: list[str] = []

    class FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def get(self, url: str, **kwargs: object) -> _FakeResponse:
            calls.append(url)
            return handler("GET", url)

        def post(self, url: str, **kwargs: object) -> _FakeResponse:
            calls.append(url)
            return handler("POST", url)

    monkeypatch.setattr(sd_backend.httpx, "Client", FakeClient)
    return calls


def test_sysinfo_version_neo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")

    def handler(method: str, url: str) -> _FakeResponse:
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": "neo"})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(
                200,
                {
                    "sd_model_checkpoint": "animaOfficial_preview3Base.safetensors",
                    "forge_preset": "anima",
                },
            )
        raise AssertionError(f"unexpected {method} {url}")

    calls = _install_client(monkeypatch, handler)
    profile = detect_sd_backend(BASE)
    assert profile.flavor == "neo"
    assert profile.version.casefold() == "neo"
    assert profile.preset == "anima"
    assert profile.supports_reload_checkpoint is False
    assert "animaOfficial" in profile.checkpoint
    assert not any("cmd-flags" in u for u in calls)


def test_sysinfo_version_neo_with_build(monkeypatch: pytest.MonkeyPatch) -> None:
    """Живой Forge Neo отдаёт Version «neo 2.28», не ровно «neo»."""
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")

    def handler(method: str, url: str) -> _FakeResponse:
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": "neo 2.28"})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(
                200,
                {
                    "sd_model_checkpoint": "novaFurryXL_ilV180A.safetensors",
                    "forge_preset": "",
                },
            )
        raise AssertionError(f"unexpected {method} {url}")

    calls = _install_client(monkeypatch, handler)
    profile = detect_sd_backend(BASE)
    assert profile.flavor == "neo"
    assert profile.version == "neo 2.28"
    assert profile.preset == "other"
    assert profile.supports_reload_checkpoint is False
    assert not any("reload-checkpoint" in u for u in calls)
    assert not any("sd-modules" in u for u in calls)


def test_stale_forge_preset_anima_ignored_for_xl_checkpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """forge_preset=anima при novaFurryXL не даёт preset=anima (чекпоинт важнее)."""
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")

    def handler(method: str, url: str) -> _FakeResponse:
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": "neo 2.28"})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(
                200,
                {
                    "sd_model_checkpoint": "novaFurryXL_ilV180A.safetensors [56d4db7a9e]",
                    "forge_preset": "anima",
                },
            )
        raise AssertionError(f"unexpected {method} {url}")

    _install_client(monkeypatch, handler)
    profile = detect_sd_backend(BASE)
    assert profile.flavor == "neo"
    assert profile.preset == "other"
    assert "novaFurry" in profile.checkpoint


def test_fallback_sd_modules_reload_404(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")

    def handler(method: str, url: str) -> _FakeResponse:
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(404, {})
        if url.endswith("/sdapi/v1/sd-modules"):
            return _FakeResponse(200, [])
        if url.endswith("/sdapi/v1/reload-checkpoint"):
            return _FakeResponse(404, {})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(
                200,
                {"sd_model_checkpoint": "foo.safetensors", "forge_preset": ""},
            )
        raise AssertionError(f"unexpected {method} {url}")

    calls = _install_client(monkeypatch, handler)
    profile = detect_sd_backend(BASE)
    assert profile.flavor == "neo"
    assert profile.supports_reload_checkpoint is False
    assert any("sd-modules" in u for u in calls)
    assert any("reload-checkpoint" in u for u in calls)
    assert not any("cmd-flags" in u for u in calls)


def test_sysinfo_classic_or_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")

    def handler_classic(method: str, url: str) -> _FakeResponse:
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": "1.0.0"})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(
                200,
                {"sd_model_checkpoint": "sdxl.safetensors", "forge_preset": ""},
            )
        raise AssertionError(f"unexpected {method} {url}")

    _install_client(monkeypatch, handler_classic)
    profile = detect_sd_backend(BASE)
    assert profile.flavor == "classic"
    assert profile.supports_reload_checkpoint is True
    assert profile.preset == "other"

    invalidate_sd_backend_cache()

    def handler_empty(method: str, url: str) -> _FakeResponse:
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": ""})
        if url.endswith("/sdapi/v1/sd-modules"):
            return _FakeResponse(500, {})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(200, {"sd_model_checkpoint": "x", "forge_preset": ""})
        raise AssertionError(f"unexpected {method} {url}")

    _install_client(monkeypatch, handler_empty)
    profile2 = detect_sd_backend(BASE)
    assert profile2.flavor == "classic"


def test_flavor_override_classic_beats_sysinfo_neo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "classic")

    def handler(method: str, url: str) -> _FakeResponse:
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": "neo"})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(
                200,
                {
                    "sd_model_checkpoint": "animaOfficial.safetensors",
                    "forge_preset": "anima",
                },
            )
        raise AssertionError(f"unexpected {method} {url}")

    _install_client(monkeypatch, handler)
    profile = detect_sd_backend(BASE)
    assert profile.flavor == "classic"
    assert profile.supports_reload_checkpoint is True
    # preset anima только при flavor=neo
    assert profile.preset == "other"


def test_cache_ttl_avoids_repeat_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")
    hits = {"n": 0}

    def handler(method: str, url: str) -> _FakeResponse:
        hits["n"] += 1
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": "neo"})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(
                200,
                {"sd_model_checkpoint": "anima.safetensors", "forge_preset": "anima"},
            )
        raise AssertionError(f"unexpected {method} {url}")

    _install_client(monkeypatch, handler)
    p1 = detect_sd_backend(BASE)
    first_hits = hits["n"]
    assert first_hits >= 1
    p2 = detect_sd_backend(BASE)
    assert hits["n"] == first_hits
    assert p1 == p2


def test_invalidate_clears_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")
    hits = {"n": 0}

    def handler(method: str, url: str) -> _FakeResponse:
        hits["n"] += 1
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": "neo"})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(
                200,
                {"sd_model_checkpoint": "anima.safetensors", "forge_preset": "anima"},
            )
        raise AssertionError(f"unexpected {method} {url}")

    _install_client(monkeypatch, handler)
    detect_sd_backend(BASE)
    first = hits["n"]
    invalidate_sd_backend_cache(BASE)
    detect_sd_backend(BASE)
    assert hits["n"] > first


def test_url_change_does_not_reuse_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    """Смена URL не берёт кэш другого адреса."""
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")
    hits: list[str] = []

    def handler(method: str, url: str) -> _FakeResponse:
        hits.append(url)
        if "sd-a.test" in url:
            if url.endswith("/internal/sysinfo"):
                return _FakeResponse(200, {"Version": "neo"})
            if url.endswith("/sdapi/v1/options"):
                return _FakeResponse(
                    200,
                    {"sd_model_checkpoint": "anima.safetensors", "forge_preset": "anima"},
                )
        if "sd-b.test" in url:
            if url.endswith("/internal/sysinfo"):
                return _FakeResponse(200, {"Version": "1.0.0"})
            if url.endswith("/sdapi/v1/options"):
                return _FakeResponse(
                    200,
                    {"sd_model_checkpoint": "sdxl.safetensors", "forge_preset": ""},
                )
        raise AssertionError(f"unexpected {method} {url}")

    _install_client(monkeypatch, handler)
    p_a = detect_sd_backend("http://sd-a.test:7860")
    n_after_a = len(hits)
    detect_sd_backend("http://sd-a.test:7860")
    assert len(hits) == n_after_a
    p_b = detect_sd_backend("http://sd-b.test:7860")
    assert len(hits) > n_after_a
    assert p_a.flavor == "neo"
    assert p_b.flavor == "classic"


def test_trailing_slash_shares_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")
    hits = {"n": 0}

    def handler(method: str, url: str) -> _FakeResponse:
        hits["n"] += 1
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": "neo"})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(
                200,
                {"sd_model_checkpoint": "anima.safetensors", "forge_preset": "anima"},
            )
        raise AssertionError(f"unexpected {method} {url}")

    _install_client(monkeypatch, handler)
    detect_sd_backend("http://sd.test:7860")
    first = hits["n"]
    detect_sd_backend("http://sd.test:7860/")
    assert hits["n"] == first


def test_cache_expires_after_ttl_allows_flavor_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TTL 45 с: после истечения повторный detect ходит в сеть (Neo↔classic без рестарта)."""
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")
    clock = {"t": 1000.0}
    monkeypatch.setattr(sd_backend.time, "monotonic", lambda: clock["t"])
    version = {"v": "neo"}
    hits = {"n": 0}

    def handler(method: str, url: str) -> _FakeResponse:
        hits["n"] += 1
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": version["v"]})
        if url.endswith("/sdapi/v1/options"):
            ck = "anima.safetensors" if version["v"] == "neo" else "sdxl.safetensors"
            preset = "anima" if version["v"] == "neo" else ""
            return _FakeResponse(
                200,
                {"sd_model_checkpoint": ck, "forge_preset": preset},
            )
        raise AssertionError(f"unexpected {method} {url}")

    _install_client(monkeypatch, handler)
    p1 = detect_sd_backend(BASE)
    assert p1.flavor == "neo"
    first = hits["n"]
    clock["t"] += 44.0
    p2 = detect_sd_backend(BASE)
    assert hits["n"] == first
    assert p2.flavor == "neo"

    clock["t"] += 2.0
    version["v"] = "1.0.0"
    p3 = detect_sd_backend(BASE)
    assert hits["n"] > first
    assert p3.flavor == "classic"


def test_invalidate_then_detect_hits_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """После invalidate_sd_backend_cache следующий detect снова ходит в сеть."""
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")
    hits = {"n": 0}

    def handler(method: str, url: str) -> _FakeResponse:
        hits["n"] += 1
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": "neo"})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(
                200,
                {"sd_model_checkpoint": "anima.safetensors", "forge_preset": "anima"},
            )
        raise AssertionError(f"unexpected {method} {url}")

    _install_client(monkeypatch, handler)
    detect_sd_backend(BASE)
    first = hits["n"]
    invalidate_sd_backend_cache()
    detect_sd_backend(BASE)
    assert hits["n"] > first


def test_cmd_flags_never_called(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sd_backend.settings, "sd_webui_flavor", "auto")

    def handler(method: str, url: str) -> _FakeResponse:
        assert "cmd-flags" not in url
        if url.endswith("/internal/sysinfo"):
            return _FakeResponse(200, {"Version": "neo"})
        if url.endswith("/sdapi/v1/options"):
            return _FakeResponse(200, {"sd_model_checkpoint": "x", "forge_preset": "anima"})
        raise AssertionError(f"unexpected {method} {url}")

    calls = _install_client(monkeypatch, handler)
    detect_sd_backend(BASE)
    assert not any("cmd-flags" in u for u in calls)


@pytest.mark.parametrize("checkpoint", [
    "NovaFurryAMV60.safetensors", "novaFurryAM_v4029B.safetensors",
    "animaOfficial_preview3Base.safetensors",
])
def test_anima_family_checkpoint_names(checkpoint: str) -> None:
    assert sd_backend.checkpoint_looks_like_anima(checkpoint)


def test_xl_is_not_anima_even_with_stale_anima_preset() -> None:
    assert not sd_backend.checkpoint_looks_like_anima("novaFurryXL_ilV180A.safetensors")
    assert sd_backend._resolve_preset(
        "neo", forge_preset="anima", checkpoint="novaFurryXL_ilV180A.safetensors",
    ) == "other"
