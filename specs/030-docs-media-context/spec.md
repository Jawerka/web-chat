# Feature 030: Document, media and context budgets

## Problem
DOCX extraction skips tables, orphan cleanup scans only a recent slice of the media library, and conversation history is capped by message count rather than actual context size.

## User stories
1. As an operator, I need DOCX paragraph and table content in predictable order.
2. As a maintainer, I need orphan cleanup to eventually inspect every candidate without weakening reference or freshness protections.
3. As an operator, I need long conversations to stay inside the model context budget without dropping the current request or breaking tool-call pairs.

## Requirements
- FR001: Extract DOCX body paragraphs and table cells in document order; mark table row and cell positions.
- FR002: Replace fixed recent-asset truncation with cursor-based batches over all cleanup candidates.
- FR003: Preserve age, reference, upload, and favorite exclusions before deletion; never delete assets when DB reference state is unavailable.
- FR004: Bound cleanup work and resume after each batch using a stable cursor; repeated sweeps make progress.
- FR005: Build LLM history to a configurable token budget using the configured model tokenizer when available and a conservative fallback otherwise.
- FR006: Always preserve required system instructions and the current user input; include complete assistant tool-call plus tool-result groups.
- FR007: Drop or compact oldest complete history groups first and mark truncation diagnostically.
- FR008: Full RAG chunk retrieval is explicitly out of scope for this plan.

## Acceptance
- A synthetic DOCX returns paragraphs and labelled table rows in order.
- An orphan beyond index 2,000 is discovered; protected/referenced/favorite assets remain.
- Long synthetic history stays within budget while retaining current input and complete tool groups, and reports truncation.
