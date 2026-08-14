"""009: web_search ddgs default, URL override, access matrix, honest rejects."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.integrations.tool_definitions import PRESET_TOOL_NAMES, tools_for_preset_slug
from app.integrations.tool_executor import ToolExecutor
from app.services.agent.subagent import web_fetch
from app.services.agent.subagent.roles import get_role_profile, web_role_tools


@pytest.mark.asyncio
async def test_web_search_ddgs_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web_fetch.settings, "web_search_url", "")
    monkeypatch.setattr(web_fetch.settings, "web_search_max_results", 5)

    async def _fake_ddgs(query: str) -> dict:
        return {
            "status": "ok",
            "query": query,
            "provider": "ddgs",
            "results": [
                {
                    "title": "Example",
                    "url": "https://example.com/a",
                    "snippet": "Hello",
                }
            ],
        }

    with patch.object(web_fetch, "_web_search_via_ddgs", side_effect=_fake_ddgs):
        payload = await web_fetch.web_search_query("find something online")
    assert payload["status"] == "ok"
    assert payload["provider"] == "ddgs"
    assert payload["query"] == "find something online"
    assert payload["results"][0]["url"] == "https://example.com/a"


@pytest.mark.asyncio
async def test_web_search_ddgs_empty_results(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web_fetch.settings, "web_search_url", "")

    async def _empty(query: str) -> dict:
        return {
            "status": "ok",
            "query": query,
            "provider": "ddgs",
            "results": [],
        }

    with patch.object(web_fetch, "_web_search_via_ddgs", side_effect=_empty):
        payload = await web_fetch.web_search_query("obscure zzzxxyy")
    assert payload["status"] == "ok"
    assert payload["results"] == []


@pytest.mark.asyncio
async def test_web_search_via_ddgs_maps_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web_fetch.settings, "web_search_url", "")
    monkeypatch.setattr(web_fetch.settings, "web_search_max_results", 2)

    def _fake_search(query: str, max_results: int) -> list[dict[str, str]]:
        assert query == "q"
        assert max_results == 2
        return [
            {"title": "A", "url": "https://a.example/", "snippet": "a"},
            {"title": "B", "url": "https://b.example/", "snippet": "b"},
        ]

    with patch.object(web_fetch, "_ddgs_text_search", side_effect=_fake_search):
        payload = await web_fetch._web_search_via_ddgs("q")
    assert payload["provider"] == "ddgs"
    assert len(payload["results"]) == 2


@pytest.mark.asyncio
async def test_web_search_empty_query() -> None:
    payload = await web_fetch.web_search_query("   ")
    assert payload["status"] == "rejected"
    assert payload["error"] == "empty_query"
    assert "results" not in payload or payload.get("results") in (None, [])


@pytest.mark.asyncio
async def test_web_search_provider_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web_fetch.settings, "web_search_url", "")

    def _boom(query: str, max_results: int) -> list:
        raise RuntimeError("upstream down")

    with patch.object(web_fetch, "_ddgs_text_search", side_effect=_boom):
        payload = await web_fetch._web_search_via_ddgs("q")
    assert payload["status"] == "rejected"
    assert payload["error"] == "provider_error"
    assert "results" not in payload


@pytest.mark.asyncio
async def test_web_search_url_override_skips_ddgs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        web_fetch.settings,
        "web_search_url",
        "http://203.0.113.50/search",
    )
    monkeypatch.setattr(web_fetch.settings, "web_search_max_results", 5)
    ddgs_mock = AsyncMock(side_effect=AssertionError("ddgs must not run"))

    body = json.dumps(
        {
            "results": [
                {
                    "title": "Hit",
                    "url": "https://example.com/hit",
                    "snippet": "snip",
                }
            ]
        }
    ).encode()

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.headers = {"content-type": "application/json"}
    mock_response.encoding = "utf-8"
    mock_response.url = "http://203.0.113.50/search?q=hello"
    mock_response.raise_for_status = MagicMock()

    async def _aiter_bytes():
        yield body

    mock_response.aiter_bytes = _aiter_bytes

    class _StreamCM:
        async def __aenter__(self):
            return mock_response

        async def __aexit__(self, *args):
            return False

    mock_client = MagicMock()
    mock_client.stream = MagicMock(return_value=_StreamCM())

    class _ClientCM:
        async def __aenter__(self):
            return mock_client

        async def __aexit__(self, *args):
            return False

    with (
        patch.object(web_fetch, "_web_search_via_ddgs", ddgs_mock),
        patch.object(web_fetch.httpx, "AsyncClient", return_value=_ClientCM()),
    ):
        payload = await web_fetch.web_search_query("hello")

    assert payload["status"] == "ok"
    assert payload["provider"] == "url"
    assert payload["results"][0]["url"] == "https://example.com/hit"
    ddgs_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_web_search_handler_timeout_mapping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(web_fetch.settings, "web_search_url", "")

    async def _timeout(query: str) -> dict:
        raise httpx.TimeoutException("slow")

    with patch.object(web_fetch, "web_search_query", side_effect=_timeout):
        executor = ToolExecutor()
        result = await executor.run("web_search", {"query": "x"})
    payload = json.loads(result.content)
    assert payload["status"] == "rejected"
    assert payload["error"] == "timeout"


def test_default_preset_includes_web_search() -> None:
    assert "web_search" in PRESET_TOOL_NAMES["default"]
    names = {t["function"]["name"] for t in tools_for_preset_slug("default")}
    assert "web_search" in names


def test_image_document_presets_exclude_web_search() -> None:
    for slug in ("image_gen", "img2img", "document_analysis"):
        assert "web_search" not in PRESET_TOOL_NAMES[slug]


def test_web_role_always_has_web_search(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.services.agent.subagent.roles.settings.web_search_url",
        "",
    )
    assert web_role_tools() == ("fetch_url", "web_search")
    assert "web_search" in get_role_profile("web", depth=1).tool_names
    general = get_role_profile("general", depth=1)
    assert "web_search" not in general.tool_names


def test_finalize_search_hits_ids_dedupe_snippet_cap() -> None:
    long = "x" * 500
    hits = web_fetch.finalize_search_hits(
        [
            {"title": "A", "url": "https://Example.com/a/", "snippet": long},
            {"title": "Dup", "url": "https://example.com/a", "snippet": "dup"},
            {"title": "B", "url": "https://b.example/", "snippet": "short"},
        ]
    )
    assert [h["id"] for h in hits] == [1, 2]
    assert hits[0]["url"] == "https://Example.com/a/"
    assert len(hits[0]["snippet"]) <= web_fetch.WEB_SEARCH_SNIPPET_MAX_CHARS
    assert hits[0]["snippet"].endswith("…")
    text = web_fetch.format_results_text(hits)
    assert "[1]" in text and "[2]" in text
    assert "URL: https://Example.com/a/" in text


@pytest.mark.asyncio
async def test_web_search_ok_includes_results_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(web_fetch.settings, "web_search_url", "")

    async def _fake(query: str) -> dict:
        return {
            "status": "ok",
            "query": query,
            "provider": "ddgs",
            "results": [
                {"title": "T", "url": "https://t.example/", "snippet": "s"},
            ],
        }

    with patch.object(web_fetch, "_web_search_via_ddgs", side_effect=_fake):
        payload = await web_fetch.web_search_query("q")
    assert payload["results"][0]["id"] == 1
    assert "[1]" in payload["results_text"]
