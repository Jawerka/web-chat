"""Свёртка итога субагента для tool-result родителя."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from app.config import settings

MAX_QUOTES = 3
MAX_QUOTE_CHARS = 400
ARTIFACT_KINDS = frozenset({"image", "document", "url"})


@dataclass
class SubagentResult:
    """Контракт свёртки (result_json и tool-message родителя)."""

    status: str
    summary: str
    run_id: str
    role: str
    depth: int
    truncated: bool = False
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    quotes: list[str] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "status": self.status,
            "summary": self.summary,
            "run_id": self.run_id,
            "role": self.role,
            "depth": self.depth,
            "truncated": self.truncated,
            "artifacts": self.artifacts,
            "quotes": self.quotes,
        }
        if self.error:
            payload["error"] = self.error
        return payload


def _clip(text: str, limit: int) -> str:
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    if limit == 1:
        return "…"
    return text[: limit - 1] + "…"


def _normalize_quotes(quotes: list[str] | None) -> list[str]:
    out: list[str] = []
    for raw in quotes or []:
        item = _clip(str(raw).strip(), MAX_QUOTE_CHARS)
        if item:
            out.append(item)
        if len(out) >= MAX_QUOTES:
            break
    return out


def _normalize_artifacts(artifacts: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in artifacts or []:
        kind = str(raw.get("kind") or "").strip().lower()
        if kind not in ARTIFACT_KINDS:
            continue
        item: dict[str, Any] = {"kind": kind}
        for key in ("url", "asset_id", "attachment_id"):
            value = raw.get(key)
            if value:
                item[key] = str(value)
        out.append(item)
    return out


def artifacts_from_images(
    urls: list[str] | None,
    asset_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Артефакты kind=image из URL/asset id результата SD-tools."""
    from app.integrations.media_utils import parse_asset_id_from_url

    out: list[dict[str, Any]] = []
    aids = list(asset_ids or [])
    for i, raw_url in enumerate(urls or []):
        url = str(raw_url).strip()
        if not url:
            continue
        item: dict[str, Any] = {"kind": "image", "url": url}
        aid: str | None = None
        if i < len(aids) and aids[i]:
            aid = str(aids[i])
        else:
            parsed = parse_asset_id_from_url(url)
            if parsed is not None:
                aid = str(parsed)
        if aid:
            item["asset_id"] = aid
        out.append(item)
    return out


def quotes_from_extract(text: str) -> list[str]:
    """До MAX_QUOTES цитат ≤ MAX_QUOTE_CHARS из длинного extract_text."""
    raw = (text or "").strip()
    if not raw:
        return []
    if raw.startswith("Ошибка extract_text") or raw.startswith("Ошибка:"):
        return []
    if raw.startswith("{") and '"hits"' in raw[:80]:
        return quotes_from_search_payload(raw)
    chunks: list[str] = []
    parts = [p.strip() for p in raw.split("\n\n") if p.strip()]
    if not parts:
        parts = [raw]
    for part in parts:
        clipped = _clip(part, MAX_QUOTE_CHARS)
        if clipped and clipped not in chunks:
            chunks.append(clipped)
        if len(chunks) >= MAX_QUOTES:
            break
    if len(chunks) < MAX_QUOTES and len(raw) > MAX_QUOTE_CHARS:
        step = MAX_QUOTE_CHARS
        start = step
        while len(chunks) < MAX_QUOTES and start < len(raw):
            window = _clip(raw[start : start + step].strip(), MAX_QUOTE_CHARS)
            if window and window not in chunks:
                chunks.append(window)
            start += step
    return chunks[:MAX_QUOTES]


def quotes_from_search_payload(content: str) -> list[str]:
    """Цитаты из JSON результата search_conversation_documents."""
    try:
        payload = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return []
    hits = payload.get("hits") if isinstance(payload, dict) else None
    if not isinstance(hits, list):
        return []
    quotes: list[str] = []
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        quote = str(hit.get("quote") or hit.get("snippet") or "").strip()
        if quote:
            quotes.append(_clip(quote, MAX_QUOTE_CHARS))
        if len(quotes) >= MAX_QUOTES:
            break
    return quotes


def merge_web_sources(
    existing: list[dict[str, Any]] | None,
    new_items: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Merge web source registries; dedupe by URL (first wins)."""
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in list(existing or []) + list(new_items or []):
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        entry: dict[str, Any] = {
            "url": url,
            "source": str(item.get("source") or "web_search"),
        }
        title = str(item.get("title") or "").strip()
        if title:
            entry["title"] = title
        hid = item.get("id")
        if isinstance(hid, int) and hid >= 1:
            entry["id"] = hid
        elif hid is not None:
            try:
                parsed_id = int(hid)
                if parsed_id >= 1:
                    entry["id"] = parsed_id
            except (TypeError, ValueError):
                pass
        out.append(entry)
    return out


def web_sources_from_search_payload(payload: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or payload.get("status") == "rejected":
        return []
    items: list[dict[str, Any]] = []
    for hit in payload.get("results") or []:
        if not isinstance(hit, dict):
            continue
        url = str(hit.get("url") or "").strip()
        if not url:
            continue
        entry: dict[str, Any] = {
            "url": url,
            "title": str(hit.get("title") or ""),
            "source": "web_search",
        }
        hid = hit.get("id")
        if hid is not None:
            try:
                entry["id"] = int(hid)
            except (TypeError, ValueError):
                pass
        items.append(entry)
    return merge_web_sources(None, items)


def web_sources_from_fetch_payload(
    payload: dict[str, Any] | None,
    *,
    fallback_url: str = "",
) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or payload.get("status") == "rejected":
        return []
    url = str(payload.get("url") or fallback_url or "").strip()
    if not url:
        return []
    title = str(payload.get("title") or "").strip()
    entry: dict[str, Any] = {"url": url, "source": "fetch_url"}
    if title:
        entry["title"] = title
    return [entry]


def web_sources_from_fold_artifacts(
    artifacts: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for art in artifacts or []:
        if not isinstance(art, dict):
            continue
        if str(art.get("kind") or "").lower() != "url":
            continue
        url = str(art.get("url") or "").strip()
        if not url:
            continue
        items.append({"url": url, "source": "web_search", "title": str(art.get("title") or "")})
    return merge_web_sources(None, items)


def quotes_from_web_search_payload(content: str) -> list[str]:
    """Quotes from web_search tool JSON (snippets)."""
    try:
        payload = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return []
    if not isinstance(payload, dict) or payload.get("status") == "rejected":
        return []
    quotes: list[str] = []
    for hit in payload.get("results") or []:
        if not isinstance(hit, dict):
            continue
        snippet = str(hit.get("snippet") or "").strip()
        if snippet:
            quotes.append(_clip(snippet, MAX_QUOTE_CHARS))
        if len(quotes) >= MAX_QUOTES:
            break
    return quotes


def artifacts_from_web_search_payload(content: str) -> list[dict[str, Any]]:
    """URL artifacts from web_search tool JSON."""
    try:
        payload = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return []
    if not isinstance(payload, dict) or payload.get("status") == "rejected":
        return []
    out: list[dict[str, Any]] = []
    for hit in payload.get("results") or []:
        if not isinstance(hit, dict):
            continue
        url = str(hit.get("url") or "").strip()
        if not url:
            continue
        art = {"kind": "url", "url": url}
        if art not in out:
            out.append(art)
    return out


def compact_document_search_hits(
    hits: list[dict[str, Any]] | None,
    *,
    max_chars: int | None = None,
) -> list[dict[str, Any]]:
    """Сжать RAG-хиты до `{attachment_id, quote, score}` в бюджете свёртки."""
    budget = int(settings.max_subagent_result_chars if max_chars is None else max_chars)
    out: list[dict[str, Any]] = []
    for hit in hits or []:
        aid = hit.get("attachment_id")
        if not aid:
            continue
        quote = _clip(str(hit.get("quote") or hit.get("snippet") or "").strip(), MAX_QUOTE_CHARS)
        try:
            score = round(float(hit.get("score") or 0.0), 4)
        except (TypeError, ValueError):
            score = 0.0
        item = {"attachment_id": str(aid), "quote": quote, "score": score}
        candidate = out + [item]
        encoded_len = len(_dumps({"hits": candidate}))
        if encoded_len > budget:
            if not out:
                empty_hit = {
                    "attachment_id": str(aid),
                    "quote": "",
                    "score": score,
                }
                overhead = len(_dumps({"hits": [empty_hit]}))
                keep = max(0, budget - overhead - 1)
                item["quote"] = _clip(quote, keep)
                out.append(item)
            break
        out.append(item)
    return out


def strip_raw_extract_from_summary(summary: str, extracts: list[str] | None) -> str:
    """Убрать сырой extract из текста worker'а, чтобы родитель видел резюме."""
    text = str(summary or "")
    for extract in extracts or []:
        blob = str(extract or "")
        if len(blob) < 200:
            continue
        if blob in text:
            text = text.replace(blob, " ").strip()
            continue
        prefix_len = min(len(blob), 500)
        prefix = blob[:prefix_len]
        if prefix_len >= 200 and prefix in text:
            idx = text.find(prefix)
            text = text[:idx].strip()
    text = " ".join(text.split())
    return text


def fold_extract_text(content: str) -> dict[str, Any]:
    """
    Свёртка длинного extract_text для итога родителя: summary + quotes.

    Полный текст (до 50k) сюда не копируется.
    """
    raw = str(content or "")
    quotes = quotes_from_extract(raw)
    truncated = len(raw) > MAX_QUOTE_CHARS
    if quotes:
        summary = quotes[0]
    elif raw.startswith("Ошибка"):
        summary = _clip(raw, 240)
        truncated = False
    else:
        summary = f"Extracted {len(raw)} characters."
    return {
        "summary": summary,
        "quotes": quotes,
        "truncated": truncated,
        "extract_chars": len(raw),
    }


def document_artifact(attachment_id: str | None) -> dict[str, Any] | None:
    """Артефакт kind=document для свёртки."""
    aid = str(attachment_id or "").strip()
    if not aid:
        return None
    return {"kind": "document", "attachment_id": aid}


def image_urls_from_artifacts(
    artifacts: list[dict[str, Any]] | None,
) -> tuple[list[str], list[str]]:
    """URL и asset_id картинок из свёртки (для ToolResult родителя)."""
    urls: list[str] = []
    aids: list[str] = []
    for raw in artifacts or []:
        if str(raw.get("kind") or "").strip().lower() != "image":
            continue
        url = raw.get("url")
        if url:
            urls.append(str(url))
        aid = raw.get("asset_id")
        if aid:
            aids.append(str(aid))
    return urls, aids


def _dumps(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def fold_subagent_result(
    *,
    status: str,
    summary: str,
    run_id: UUID | str,
    role: str,
    depth: int,
    artifacts: list[dict[str, Any]] | None = None,
    quotes: list[str] | None = None,
    error: str | None = None,
    max_chars: int | None = None,
) -> dict[str, Any]:
    """
    JSON свёртки ≤ max_chars (по умолчанию MAX_SUBAGENT_RESULT_CHARS).

    trace_json сюда не входит — его нельзя отдавать в историю родителя.
    """
    budget = int(settings.max_subagent_result_chars if max_chars is None else max_chars)
    result = SubagentResult(
        status=status,
        summary=str(summary or ""),
        run_id=str(run_id),
        role=role,
        depth=int(depth),
        artifacts=_normalize_artifacts(artifacts),
        quotes=_normalize_quotes(quotes),
        error=str(error) if error else None,
    )
    payload = result.to_dict()
    encoded = _dumps(payload)
    if len(encoded) <= budget:
        return payload

    payload["truncated"] = True
    # Цитаты → summary; URL картинок оставляем координатору, пока влезают.
    while payload["quotes"] and len(_dumps(payload)) > budget:
        payload["quotes"].pop()

    encoded = _dumps(payload)
    if len(encoded) > budget:
        overhead = len(encoded) - len(payload["summary"])
        keep = max(0, budget - overhead - 1)
        payload["summary"] = _clip(payload["summary"], keep)

    while payload["artifacts"] and len(_dumps(payload)) > budget:
        payload["artifacts"].pop()

    encoded = _dumps(payload)
    if len(encoded) <= budget:
        return payload

    overhead = len(encoded) - len(payload["summary"])
    keep = max(0, budget - overhead - 1)
    payload["summary"] = _clip(payload["summary"], keep)
    if payload.get("error"):
        err_enc = _dumps(payload)
        if len(err_enc) > budget:
            err_keep = max(0, len(payload["error"]) - (len(err_enc) - budget) - 1)
            payload["error"] = _clip(payload["error"], err_keep)
    return payload


def fold_to_parent_tool_content(payload: dict[str, Any]) -> str:
    """Строка tool-result координатора: только свёртка, без trace."""
    clean = {k: v for k, v in payload.items() if k != "trace_json"}
    return _dumps(clean)


def cap_coordinator_tool_result(
    content: str,
    max_chars: int | None = None,
) -> str:
    """Страховка: усечь любой tool-result координатору (~8000 символов)."""
    limit = int(
        settings.max_coordinator_tool_result_chars if max_chars is None else max_chars
    )
    if len(content) <= limit:
        return content
    note = "\n[truncated]"
    keep = max(0, limit - len(note))
    return content[:keep] + note
