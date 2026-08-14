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
WEB_SEARCH_SNIPPET_MAX_CHARS = 400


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


def _max_search_results() -> int:
    try:
        n = int(settings.web_search_max_results)
    except (TypeError, ValueError):
        n = 5
    return max(1, min(n, 20))


def _hit(title: str, url: str, snippet: str) -> dict[str, str]:
    return {
        "title": title or "",
        "url": url or "",
        "snippet": snippet or "",
    }


def _normalize_hit_url(url: str) -> str:
    """Normalize URL for dedupe (lowercase scheme/host; strip trailing slash on path)."""
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
    except ValueError:
        return raw.rstrip("/")
    scheme = (parsed.scheme or "").lower()
    netloc = (parsed.netloc or "").lower()
    path = parsed.path or ""
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return urlunparse((scheme, netloc, path, parsed.params, parsed.query, ""))


def _clip_snippet(text: str, limit: int = WEB_SEARCH_SNIPPET_MAX_CHARS) -> str:
    raw = text or ""
    if limit <= 0:
        return ""
    if len(raw) <= limit:
        return raw
    if limit == 1:
        return "…"
    return raw[: limit - 1] + "…"


def finalize_search_hits(
    hits: list[dict[str, Any]] | None,
    *,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Dedupe by URL, clip snippets, assign id 1…N."""
    max_n = limit if limit is not None else _max_search_results()
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in hits or []:
        if len(out) >= max_n:
            break
        if not isinstance(raw, dict):
            continue
        url = str(raw.get("url") or "").strip()
        if not url:
            continue
        key = _normalize_hit_url(url) or url
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "id": len(out) + 1,
                "title": str(raw.get("title") or ""),
                "url": url,
                "snippet": _clip_snippet(str(raw.get("snippet") or "")),
            }
        )
    return out


def format_results_text(hits: list[dict[str, Any]] | None) -> str:
    """Human-readable numbered blocks for LLM cite [n]."""
    blocks: list[str] = []
    for hit in hits or []:
        if not isinstance(hit, dict):
            continue
        hid = hit.get("id")
        title = str(hit.get("title") or "").strip() or "(no title)"
        url = str(hit.get("url") or "").strip()
        snippet = str(hit.get("snippet") or "").strip()
        lines = [f"[{hid}] {title}", f"URL: {url}"]
        if snippet:
            lines.append(f"Snippet: {snippet}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def finalize_web_search_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Attach id/results_text on ok payloads; leave rejects unchanged."""
    if not isinstance(payload, dict) or payload.get("status") != "ok":
        return payload
    hits = finalize_search_hits(payload.get("results") or [])
    out = dict(payload)
    out["results"] = hits
    out["results_text"] = format_results_text(hits)
    return out


def _normalize_ddgs_rows(rows: list[Any], *, limit: int) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for row in rows or []:
        if len(out) >= limit:
            break
        if not isinstance(row, dict):
            continue
        url = str(row.get("href") or row.get("url") or "").strip()
        if not url:
            continue
        out.append(
            _hit(
                str(row.get("title") or ""),
                url,
                str(row.get("body") or row.get("snippet") or ""),
            )
        )
    return out


def _ddgs_text_search(query: str, max_results: int) -> list[dict[str, str]]:
    """Blocking ddgs call; run via asyncio.to_thread."""
    from ddgs import DDGS

    with DDGS() as client:
        rows = client.text(query, max_results=max_results)
    return _normalize_ddgs_rows(list(rows or []), limit=max_results)


def _looks_rate_limited(exc: BaseException) -> bool:
    text = str(exc).lower()
    return any(
        token in text
        for token in ("rate limit", "ratelimit", "too many requests", "429")
    )


def _extract_results_from_json(data: Any, *, limit: int) -> list[dict[str, str]] | None:
    """Best-effort map common search JSON shapes → results; None if not a list."""
    items: Any = None
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        for key in ("results", "items", "organic_results", "data"):
            cand = data.get(key)
            if isinstance(cand, list):
                items = cand
                break
    if not isinstance(items, list):
        return None
    out: list[dict[str, str]] = []
    for row in items:
        if len(out) >= limit:
            break
        if not isinstance(row, dict):
            continue
        url = str(
            row.get("url")
            or row.get("href")
            or row.get("link")
            or row.get("uri")
            or ""
        ).strip()
        if not url:
            continue
        out.append(
            _hit(
                str(row.get("title") or row.get("name") or ""),
                url,
                str(
                    row.get("snippet")
                    or row.get("body")
                    or row.get("content")
                    or row.get("description")
                    or ""
                ),
            )
        )
    return out


async def _web_search_via_url(base: str, query: str) -> dict[str, Any]:
    parsed = urlparse(base)
    if (parsed.scheme or "").lower() not in ("http", "https"):
        return {
            "status": "rejected",
            "error": "invalid_web_search_url",
            "query": query,
        }

    target = _search_request_url(base, query)
    limit = _max_search_results()
    max_bytes = int(settings.max_fetch_url_bytes)
    timeout = httpx.Timeout(_fetch_timeout_sec())
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": "web-chat-web_search/1.0"},
    ) as client:
        async with client.stream("GET", target) as response:
            if response.status_code == 429:
                return {
                    "status": "rejected",
                    "error": "rate_limited",
                    "query": query,
                }
            response.raise_for_status()
            data = await _read_body_capped(response, max_bytes=max_bytes)
            ctype = _content_type(response)
            raw_text = _decode_body(data, ctype, response.encoding)
            final_url = str(response.url)

    results: list[dict[str, str]] | None = None
    stripped = raw_text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            parsed_json = json.loads(raw_text)
            results = _extract_results_from_json(parsed_json, limit=limit)
        except json.JSONDecodeError:
            results = None

    if results is None:
        if "html" in ctype or stripped.lower().startswith(("<!doctype", "<html")):
            title, text = html_to_text(raw_text)
        else:
            title = ""
            text = raw_text.strip()
        text = _clip(text, int(settings.max_subagent_result_chars))
        results = [_hit(title, final_url, text)] if text or title else []

    return finalize_web_search_payload(
        {
            "status": "ok",
            "query": query,
            "provider": "url",
            "results": results[:limit],
        }
    )


async def _web_search_via_ddgs(query: str) -> dict[str, Any]:
    import asyncio

    limit = _max_search_results()
    try:
        results = await asyncio.to_thread(_ddgs_text_search, query, limit)
    except Exception as exc:
        logger.warning("ddgs web_search failed: %s", exc)
        if _looks_rate_limited(exc):
            return {
                "status": "rejected",
                "error": "rate_limited",
                "query": query,
                "detail": _clip(str(exc), 200),
            }
        return {
            "status": "rejected",
            "error": "provider_error",
            "query": query,
            "detail": _clip(str(exc), 200),
        }
    return finalize_web_search_payload(
        {
            "status": "ok",
            "query": query,
            "provider": "ddgs",
            "results": results,
        }
    )


async def web_search_query(query: str) -> dict[str, Any]:
    """
    Web search: WEB_SEARCH_URL override (GET ?q=) or built-in ddgs.

    Empty URL → ddgs. Never invents results; empty_query / provider errors → rejected.
    Successful payloads include numbered hits (id 1…N) and results_text for cite [n].
    """
    q = (query or "").strip()
    if not q:
        return {"status": "rejected", "error": "empty_query", "query": ""}

    base = (settings.web_search_url or "").strip()
    if base:
        return finalize_web_search_payload(await _web_search_via_url(base, q))
    return finalize_web_search_payload(await _web_search_via_ddgs(q))
