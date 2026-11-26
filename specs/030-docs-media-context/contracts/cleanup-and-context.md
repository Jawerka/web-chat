# Cleanup and context contract

Cleanup fetches stable, ascending ID pages and evaluates each candidate with the existing freshness, reference, upload, and favorite policy. Fail closed on unknown reference state; delete bounded pages and advance cursor only after processing.

History budgeter preserves system messages, the current user message, and complete tool-call/result groups. It prunes the oldest conversational groups first and reports truncation outside user-visible answer text. RAG full-chunk retrieval remains out of scope.
