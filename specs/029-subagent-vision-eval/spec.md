# Feature 029: Scoped vision inputs and image-worker evaluation

## Problem
The image subagent currently receives attachment identifiers as text, so SD work cannot inspect a user image through the vision model. Its summary can also imply visual verification that never happened. Delegation has no fixed, reproducible evaluation set.

## User stories
1. As an operator, I want the image worker to see only images attached to this conversation's source message, using normal vision URL parts.
2. As an operator, I want a Russian result that distinguishes generation, modification, and actual visual verification.
3. As a maintainer, I want a fixed mock-based task set comparing direct and delegated paths without claiming real-world quality gains.

## Requirements
- FR001: Resolve requested attachment IDs from the DB and enforce conversation + source-message scope.
- FR002: Pass available image attachments as image_url parts rewritten through /media/asset/{id}/llm; never inline base64 or parent history.
- FR003: Ignore out-of-scope/unavailable images and report a bounded warning.
- FR004: Image results label SD generation and modification independently.
- FR005: Never label an output visually checked unless the output image itself was sent to vision; current worker must state when this was not done.
- FR006: Provide 10–15 fixed evaluation cases and a repeatable mock report for completeness, sources, image behavior, duration, LLM calls, and cancellation.
- FR007: Keep concurrency and role tool allowlists unchanged.

## Acceptance
- Authorized image becomes an image URL part; foreign and unsupported IDs do not.
- No base64 or unrelated chat history reaches the LLM.
- Successful SD operation is not presented as visually verified.
- Evaluation suite has 10–15 deterministic cases and explicitly labels mock-only observations.
