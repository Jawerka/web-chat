"""Small helpers shared by direct web/document tools and the chat UI."""

from __future__ import annotations

import json
from typing import Any

_MAX_QUOTE_CHARS = 1200

def _clip(text: str, limit: int) -> str:
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    return text[:max(0, limit - 1)] + "…"

def _dumps(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

def merge_web_sources(
    existing: list[dict[str, Any]] | None,
    new_items: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Merge by URL, fill known metadata, then assign one global display order."""
    out: list[dict[str, Any]] = []
    positions: dict[str, dict[str, Any]] = {}
    for item in list(existing or []) + list(new_items or []):
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if not url:
            continue
        entry = positions.get(url)
        if entry is None:
            entry = {
                "url": url,
                "source_id": str(item.get("source_id") or f"url:{url}"),
                "source": str(item.get("source") or "web_search"),
            }
            positions[url] = entry
            out.append(entry)
        for field_name in ("title",):
            value = str(item.get(field_name) or "").strip()
            if value and not entry.get(field_name):
                entry[field_name] = value
        provenance = item.get("provenance")
        if isinstance(provenance, list):
            merged = list(entry.get("provenance") or [])
            for origin in provenance:
                origin = str(origin)
                if origin and origin not in merged:
                    merged.append(origin)
            if merged:
                entry["provenance"] = merged
    for source_index, item in enumerate(out, start=1):
        item["id"] = source_index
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
            "source_id": f"url:{url}",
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

def compact_document_search_hits(
    hits: list[dict[str, Any]] | None,
    *,
    max_chars: int | None = None,
) -> list[dict[str, Any]]:
    """Сжать RAG-хиты до `{attachment_id, quote, score}` в бюджете свёртки."""
    budget = int(4096 if max_chars is None else max_chars)
    out: list[dict[str, Any]] = []
    for hit in hits or []:
        aid = hit.get("attachment_id")
        if not aid:
            continue
        quote = _clip(str(hit.get("quote") or hit.get("snippet") or "").strip(), _MAX_QUOTE_CHARS)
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
