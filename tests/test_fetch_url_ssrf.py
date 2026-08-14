"""T048: fetch_url SSRF deny + HTML→text fold; web_search ddgs/role matrix (009)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.integrations.tool_executor import ToolExecutor
from app.services.agent.subagent.folding import fold_subagent_result
from app.services.agent.subagent.roles import get_role_profile, web_role_tools
from app.services.agent.subagent.ssrf import (
    FetchUrlDenied,
    check_fetch_url_allowed,
    clear_ssrf_caches,
    is_fetch_url_allowed,
)
from app.services.agent.subagent.web_fetch import fetch_url_page, html_to_text


@pytest.fixture(autouse=True)
def _clear_ssrf_dns_cache() -> Iterator[None]:
    clear_ssrf_caches()
    yield
    clear_ssrf_caches()


def test_loopback_denied() -> None:
    for url in (
        "http://127.0.0.1/",
        "http://127.0.0.1:8090/secret",
        "http://localhost/",
        "http://[::1]/",
    ):
        assert is_fetch_url_allowed(url) is False
        with pytest.raises(FetchUrlDenied) as exc:
            check_fetch_url_allowed(url)
        assert exc.value.reason in {"ssrf_denied", "invalid_scheme"}


def test_private_denied() -> None:
    for url in (
        "http://192.168.88.1/",
        "http://10.0.0.5/admin",
        "http://172.16.1.1/",
        "http://100.64.0.1/",
        "http://169.254.169.254/latest/meta-data/",
    ):
        assert is_fetch_url_allowed(url) is False
        with pytest.raises(FetchUrlDenied) as exc:
            check_fetch_url_allowed(url)
        assert exc.value.reason == "ssrf_denied"


def test_non_http_scheme_denied() -> None:
    assert is_fetch_url_allowed("file:///etc/passwd") is False
    assert is_fetch_url_allowed("ftp://example.com/a") is False


@pytest.mark.asyncio
async def test_fetch_url_handler_rejects_loopback() -> None:
    executor = ToolExecutor()
    result = await executor.run("fetch_url", {"url": "http://127.0.0.1/"})
    payload = json.loads(result.content)
    assert payload["status"] == "rejected"
    assert payload["error"] == "ssrf_denied"


@pytest.mark.asyncio
async def test_fetch_url_handler_rejects_private() -> None:
    executor = ToolExecutor()
    result = await executor.run("fetch_url", {"url": "http://192.168.88.37:8989/v1"})
    payload = json.loads(result.content)
    assert payload["status"] == "rejected"
    assert payload["error"] == "ssrf_denied"


def test_html_to_text_strips_markup() -> None:
    title, text = html_to_text(
        "<html><head><title>Public Page</title>"
        "<script>evil()</script></head>"
        "<body><h1>Hello</h1><p>World of LAN chat.</p></body></html>"
    )
    assert title == "Public Page"
    assert "Hello" in text
    assert "World of LAN chat." in text
    assert "<" not in text
    assert "evil" not in text


class _FakeStreamResponse:
    def __init__(
        self,
        *,
        url: str,
        body: bytes,
        status_code: int = 200,
        content_type: str = "text/html; charset=utf-8",
    ) -> None:
        self.status_code = status_code
        self.headers = {"content-type": content_type, "content-length": str(len(body))}
        self.url = httpx.URL(url)
        self.encoding = "utf-8"
        self._body = body

    async def aiter_bytes(self):
        yield self._body

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                "error",
                request=httpx.Request("GET", str(self.url)),
                response=httpx.Response(self.status_code),
            )

    async def __aenter__(self) -> _FakeStreamResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


@pytest.mark.asyncio
async def test_mock_public_page_folded() -> None:
    """Public TEST-NET URL: HTML→text fold, no raw tags, fits subagent budget."""
    public_url = "http://203.0.113.10/article"
    html = (
        b"<!DOCTYPE html><html><head><title>Article Title</title></head>"
        b"<body><p>First paragraph about cats.</p>"
        b"<p>Second paragraph about dogs.</p></body></html>"
    )

    fake_client = MagicMock()
    fake_client.stream = MagicMock(
        return_value=_FakeStreamResponse(url=public_url, body=html),
    )
    fake_client.__aenter__ = AsyncMock(return_value=fake_client)
    fake_client.__aexit__ = AsyncMock(return_value=None)

    with patch("httpx.AsyncClient", return_value=fake_client):
        with patch(
            "app.services.agent.subagent.web_fetch.check_fetch_url_allowed",
            side_effect=lambda u: u,
        ):
            page = await fetch_url_page(public_url)

    assert page["title"] == "Article Title"
    assert "First paragraph about cats." in page["text"]
    assert "<p>" not in page["text"]
    assert "script" not in page["text"].lower()

    folded = fold_subagent_result(
        status="succeeded",
        summary=page["text"][:200],
        run_id="00000000-0000-0000-0000-000000000099",
        role="web",
        depth=1,
        artifacts=[{"kind": "url", "url": page["url"]}],
        quotes=[page["text"][:120]],
    )
    encoded = json.dumps(folded, ensure_ascii=False)
    assert len(encoded) <= 4096
    assert folded["status"] == "succeeded"
    assert folded["artifacts"][0]["kind"] == "url"
    assert "<html>" not in encoded


@pytest.mark.asyncio
async def test_fetch_url_via_executor_mock_page() -> None:
    public_url = "http://203.0.113.10/news"

    with patch(
        "app.services.agent.subagent.web_fetch.fetch_url_page",
        new=AsyncMock(
            return_value={
                "url": public_url,
                "title": "News",
                "text": "Folded news body.",
                "truncated": False,
            }
        ),
    ):
        executor = ToolExecutor()
        result = await executor.run("fetch_url", {"url": public_url})

    payload = json.loads(result.content)
    assert payload["title"] == "News"
    assert payload["text"] == "Folded news body."
    assert "<" not in payload["text"]


@pytest.mark.asyncio
async def test_web_search_empty_url_uses_ddgs_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.services.agent.subagent.web_fetch.settings.web_search_url",
        "",
    )
    monkeypatch.setattr(
        "app.config.settings.web_search_url",
        "",
    )

    async def _fake(query: str) -> dict:
        return {
            "status": "ok",
            "query": query,
            "provider": "ddgs",
            "results": [
                {
                    "title": "T",
                    "url": "https://example.com/",
                    "snippet": "S",
                }
            ],
        }

    with patch(
        "app.services.agent.subagent.web_fetch._web_search_via_ddgs",
        side_effect=_fake,
    ):
        executor = ToolExecutor()
        result = await executor.run("web_search", {"query": "find something online"})
    payload = json.loads(result.content)
    assert payload["status"] == "ok"
    assert payload["provider"] == "ddgs"
    assert "error" not in payload


def test_web_role_tools_always_include_search(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.agent.subagent.roles.settings.web_search_url", "")
    assert web_role_tools() == ("fetch_url", "web_search")
    profile = get_role_profile("web", depth=1)
    assert profile.tool_names == ("fetch_url", "web_search")
    assert "web_search" in profile.tool_names

    general = get_role_profile("general", depth=1)
    assert "fetch_url" in general.tool_names
    assert "extract_text" in general.tool_names
    assert "web_search" not in general.tool_names

    monkeypatch.setattr(
        "app.services.agent.subagent.roles.settings.web_search_url",
        "http://203.0.113.50/search",
    )
    assert web_role_tools() == ("fetch_url", "web_search")
    assert "web_search" in get_role_profile("web", depth=1).tool_names
