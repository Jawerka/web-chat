# Plan

Implement each task separately in the existing layered services. DOCX extraction remains synchronous. Media cleanup will fetch stable ID-ordered pages and apply the existing safety policy before each bounded deletion batch. Context budgeting will operate on assembled LLM messages after current input preparation, preserve tool protocol groups, and expose a diagnostic truncation marker. No external service, broker, or schema migration is planned unless the existing repository data model proves a cursor checkpoint is required.
