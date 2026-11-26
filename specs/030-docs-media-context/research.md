# Research

- T052 uses python-docx. Body order must be read from XML children because Document.paragraphs omits tables.
- T053 must preserve existing cleanup protections. Candidate paging should use the media asset primary key and a stable ascending cursor, avoiding offset pagination while records are deleted.
- T054 history builder already emits assistant tool_calls followed by tool messages. Any budgeter must retain each call/result group atomically. System prompt and latest user message are mandatory.
- Tokenizer availability and model-specific context limits are not assumed. Configuration must provide a safe budget; fallback estimate must be conservative and leave headroom.
