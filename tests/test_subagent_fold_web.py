"""010: fold ingest for web_search results."""

from __future__ import annotations

import json

from app.services.agent.subagent.folding import (
    artifacts_from_web_search_payload,
    quotes_from_web_search_payload,
)
from app.services.agent.subagent.runner import _ingest_document_tool_result


def test_quotes_and_artifacts_from_web_search_payload() -> None:
    content = json.dumps(
        {
            "status": "ok",
            "query": "q",
            "provider": "ddgs",
            "results": [
                {
                    "id": 1,
                    "title": "One",
                    "url": "https://one.example/",
                    "snippet": "alpha snippet",
                },
                {
                    "id": 2,
                    "title": "Two",
                    "url": "https://two.example/",
                    "snippet": "beta snippet",
                },
            ],
            "results_text": "[1] One\nURL: https://one.example/",
        }
    )
    quotes = quotes_from_web_search_payload(content)
    arts = artifacts_from_web_search_payload(content)
    assert "alpha snippet" in quotes[0]
    assert {"kind": "url", "url": "https://one.example/"} in arts
    assert {"kind": "url", "url": "https://two.example/"} in arts


def test_ingest_web_search_into_fold_lists() -> None:
    quotes: list[str] = []
    artifacts: list[dict] = []
    extracts: list[str] = []
    content = json.dumps(
        {
            "status": "ok",
            "results": [
                {
                    "id": 1,
                    "title": "Hit",
                    "url": "https://hit.example/page",
                    "snippet": "useful quote text",
                }
            ],
        }
    )
    _ingest_document_tool_result(
        "web_search",
        {"query": "q"},
        content,
        quotes,
        artifacts,
        extracts,
    )
    assert quotes
    assert artifacts == [{"kind": "url", "url": "https://hit.example/page"}]
