"""T015: свёртка субагента — усечение и исключение trace из истории родителя."""

from __future__ import annotations

import json
from uuid import uuid4

from app.config import settings
from app.services.agent.subagent.folding import (
    artifacts_from_images,
    cap_coordinator_tool_result,
    compact_document_search_hits,
    fold_extract_text,
    fold_subagent_result,
    fold_to_parent_tool_content,
    image_urls_from_artifacts,
    strip_raw_extract_from_summary,
)


def test_fold_truncates_over_char_budget(monkeypatch) -> None:
    monkeypatch.setattr(settings, "max_subagent_result_chars", 400)
    payload = fold_subagent_result(
        status="succeeded",
        summary="A" * 2000,
        run_id=uuid4(),
        role="document",
        depth=1,
        quotes=["quote one " * 40, "quote two " * 40, "quote three " * 40],
        artifacts=[
            {"kind": "document", "attachment_id": str(uuid4())},
            {"kind": "url", "url": "http://example.test/" + "p" * 80},
        ],
    )
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    assert len(encoded) <= 400
    assert payload["truncated"] is True
    assert "trace_json" not in payload


def test_fold_to_parent_excludes_trace_json() -> None:
    run_id = str(uuid4())
    fold = fold_subagent_result(
        status="succeeded",
        summary="Short summary for the coordinator",
        run_id=run_id,
        role="general",
        depth=1,
    )
    leaked = {**fold, "trace_json": {"rounds": [{"tool": "extract_text", "log": "secret"}]}}
    content = fold_to_parent_tool_content(leaked)
    assert "trace_json" not in content
    assert "secret" not in content
    parsed = json.loads(content)
    assert parsed["status"] == "succeeded"
    assert parsed["run_id"] == run_id
    assert "summary" in parsed


def test_cap_coordinator_tool_result_marks_truncation(monkeypatch) -> None:
    monkeypatch.setattr(settings, "max_coordinator_tool_result_chars", 80)
    raw = "X" * 200
    capped = cap_coordinator_tool_result(raw)
    assert len(capped) <= 80
    assert capped.endswith("[truncated]")
    assert cap_coordinator_tool_result("short") == "short"


def test_fold_keeps_image_artifact_for_coordinator() -> None:
    asset_id = "22222222-2222-2222-2222-222222222222"
    url = f"/media/asset/{asset_id}"
    payload = fold_subagent_result(
        status="succeeded",
        summary="Сгенерировано 1 изображение по промпту sunset over sea.",
        run_id=uuid4(),
        role="image",
        depth=1,
        artifacts=artifacts_from_images([url], [asset_id]),
    )
    assert payload["artifacts"]
    assert payload["artifacts"][0]["kind"] == "image"
    assert payload["artifacts"][0]["url"] == url
    assert payload["artifacts"][0]["asset_id"] == asset_id
    urls, aids = image_urls_from_artifacts(payload["artifacts"])
    assert urls == [url]
    assert aids == [asset_id]


def test_fold_prefers_keeping_image_artifact_when_truncating(monkeypatch) -> None:
    monkeypatch.setattr(settings, "max_subagent_result_chars", 280)
    asset_id = "22222222-2222-2222-2222-222222222222"
    url = f"/media/asset/{asset_id}"
    payload = fold_subagent_result(
        status="succeeded",
        summary="A" * 2000,
        run_id=uuid4(),
        role="image",
        depth=1,
        artifacts=artifacts_from_images([url], [asset_id]),
    )
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    assert len(encoded) <= 280
    assert payload["truncated"] is True
    assert payload["artifacts"]
    assert payload["artifacts"][0]["kind"] == "image"
    assert asset_id in payload["artifacts"][0]["url"]


def test_fold_extract_text_keeps_quotes_not_raw_body() -> None:
    blob = "UNIQDOC42" + ("W" * 50000)
    folded = fold_extract_text(blob)
    encoded = json.dumps(folded, ensure_ascii=False)
    assert blob not in encoded
    assert folded["truncated"] is True
    assert folded["quotes"]
    assert all(len(q) <= 400 for q in folded["quotes"])
    assert folded["extract_chars"] == len(blob)
    assert len(folded["summary"]) <= 400


def test_strip_raw_extract_from_summary_drops_dump() -> None:
    blob = "MARKER99" + ("Z" * 400)
    leftover = strip_raw_extract_from_summary("Intro " + blob + " Outro", [blob])
    assert "Z" * 50 not in leftover
    assert "MARKER99" not in leftover


def test_compact_search_hits_use_quote_not_snippet_key() -> None:
    aid = str(uuid4())
    hits = compact_document_search_hits(
        [
            {
                "attachment_id": aid,
                "snippet": "Neural networks in the memo.",
                "score": 0.91,
                "file_name": "notes.txt",
            }
        ]
    )
    assert hits == [
        {"attachment_id": aid, "quote": "Neural networks in the memo.", "score": 0.91}
    ]


