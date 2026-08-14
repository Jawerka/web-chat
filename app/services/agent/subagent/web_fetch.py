"""HTTP fetch for `fetch_url` / `web_search`: size cap, HTML→text."""

from __future__ import annotations

import json
import logging
import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import httpx

from app.config import settings
from app.services.agent.subagent.ssrf import FetchUrlDenied, check_fetch_url_allowed

logger = logging.getLogger(__name__)

_MAX_REDIRECTS = 5
_DEFAULT_FETCH_TIMEOUT_SEC = 30.0
_SCRIPT_STYLE = frozenset({"script", "style", "noscript", "template"})


class _HTMLTextExtractor(HTMLParser):
    """Strip tags; keep title and visible text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if lower in _SCRIPT_STYLE:
            self._skip_depth += 1
            return
        if lower == "title":
            self._in_title = True
        if lower in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self.text_parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in _SCRIPT_STYLE and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if lower == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        chunk = data.strip()
        if not chunk:
            return
        if self._in_title:
            self.title_parts.append(chunk)
        else:
            self.text_parts.append(chunk)


def html_to_text(html: str) -> tuple[str, str]:
    """Return (title, plain_text) from HTML."""
    parser = _HTMLTextExtractor()
    try:
        parser.feed(html or "")
        parser.close()
    except Exception:
        logger.debug("html_to_text: parse error", exc_info=True)
    title = " ".join(parser.title_parts).strip()
    text = " ".join(parser.text_parts)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return title, text


def _clip(text: str, limit: int) -> str:
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    if limit == 1:
        return "…"
    return text[: limit - 1] + "…"


def _fetch_timeout_sec() -> float:
    return float(min(settings.extract_timeout_sec or 30, _DEFAULT_FETCH_TIMEOUT_SEC * 2))


async def _read_body_capped(
    response: httpx.Response,
    *,
    max_bytes: int,
) -> bytes:
    chunks: list[bytes] = []
    total = 0
    async for chunk in response.aiter_bytes():
        if not chunk:
            continue
        total += len(chunk)
        if total > max_bytes:
            raise FetchUrlDenied("too_large", detail=str(max_bytes))
        chunks.append(chunk)
    return b"".join(chunks)


def _content_type(response: httpx.Response) -> str:
    return (response.headers.get("content-type") or "").split(";")[0].strip().lower()


def _decode_body(data: bytes, content_type: str, encoding: str | None) -> str:
    charset = encoding or "utf-8"
    try:
        return data.decode(charset, errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


def _fold_page_payload(
    *,
    url: str,
    title: str,
    text: str,
    truncated: bool,
) -> dict[str, Any]:
    """JSON for tool-result; text capped for LLM / parent fold."""
    budget = int(settings.max_subagent_result_chars)
    payload: dict[str, Any] = {
        "url": url,
        "title": title,
        "text": text,
        "truncated": truncated,
    }
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    if len(encoded) <= budget:
        return payload
    payload["truncated"] = True
    overhead = len(encoded) - len(payload["text"])
    keep = max(0, budget - overhead - 1)
    payload["text"] = _clip(text, keep)
    if title and len(json.dumps(payload, ensure_ascii=False, separators=(",", ":"))) > budget:
        payload["title"] = _clip(title, 120)
        overhead = len(json.dumps(payload, ensure_ascii=False, separators=(",", ":"))) - len(
            payload["text"]
        )
        keep = max(0, budget - overhead - 1)
        payload["text"] = _clip(payload["text"], keep)
    return payload


async def fetch_url_page(url: str) -> dict[str, Any]:
    """
    Fetch HTTP(S) page with SSRF checks and size cap.

    Success: {url, title, text, truncated}
    Raises FetchUrlDenied / httpx.HTTPError / TimeoutError.
    """
    current = check_fetch_url_allowed(url)
    max_bytes = int(settings.max_fetch_url_bytes)
    timeout = httpx.Timeout(_fetch_timeout_sec())

    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=False,
        headers={"User-Agent": "web-chat-fetch_url/1.0"},
    ) as client:
        for _ in range(_MAX_REDIRECTS + 1):
            check_fetch_url_allowed(current)
            async with client.stream("GET", current) as response:
                if response.status_code in {301, 302, 303, 307, 308}:
                    location = response.headers.get("location")
                    if not location:
                        raise FetchUrlDenied(
                            "fetch_failed",
                            detail="redirect_without_location",
                        )
                    nxt = urljoin(str(response.url), location)
                    current = check_fetch_url_allowed(nxt)
                    continue
                response.raise_for_status()
                cl = response.headers.get("content-length")
                if cl is not None:
                    try:
                        if int(cl) > max_bytes:
                            raise FetchUrlDenied("too_large", detail=str(max_bytes))
                    except ValueError:
                        pass
                data = await _read_body_capped(response, max_bytes=max_bytes)
                ctype = _content_type(response)
                raw_text = _decode_body(data, ctype, response.encoding)
                truncated_body = len(data) >= max_bytes
                if "html" in ctype or raw_text.lstrip().lower().startswith(
                    ("<!doctype", "<html")
                ):
                    title, text = html_to_text(raw_text)
                else:
                    title = ""
                    text = raw_text.strip()
                text_cap = int(settings.max_extract_chars)
                truncated = truncated_body or len(text) > text_cap
                if len(text) > text_cap:
                    text = _clip(text, text_cap)
                return _fold_page_payload(
                    url=str(response.url),
                    title=title,
                    text=text,
                    truncated=truncated,
                )
    raise FetchUrlDenied("fetch_failed", detail="too_many_redirects")


def _search_request_url(base: str, query: str) -> str:
    parsed = urlparse(base.strip())
    q = dict(parse_qsl(parsed.query, keep_blank_values=True))
    q["q"] = query
    return urlunparse(parsed._replace(query=urlencode(q)))


async def web_search_query(query: str) -> dict[str, Any]:
    """
    Call configured WEB_SEARCH_URL with ?q=.

    Unconfigured → rejected payload (no exception).
    """
    base = (settings.web_search_url or "").strip()
    if not base:
        return {"status": "rejected", "error": "web_search_unconfigured"}

    q = (query or "").strip()
    if not q:
        return {"status": "rejected", "error": "empty_query"}

    # Search endpoint is operator-configured; still require http(s).
    parsed = urlparse(base)
    if (parsed.scheme or "").lower() not in ("http", "https"):
        return {"status": "rejected", "error": "invalid_web_search_url"}

    target = _search_request_url(base, q)
    max_bytes = int(settings.max_fetch_url_bytes)
    timeout = httpx.Timeout(_fetch_timeout_sec())
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": "web-chat-web_search/1.0"},
    ) as client:
        async with client.stream("GET", target) as response:
            response.raise_for_status()
            data = await _read_body_capped(response, max_bytes=max_bytes)
            ctype = _content_type(response)
            raw_text = _decode_body(data, ctype, response.encoding)
            if "html" in ctype:
                title, text = html_to_text(raw_text)
            else:
                title = ""
                text = raw_text.strip()
            text = _clip(text, int(settings.max_subagent_result_chars))
            return {
                "status": "ok",
                "query": q,
                "title": title,
                "text": text,
            }
