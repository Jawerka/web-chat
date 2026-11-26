# Research

- Main agent already builds canonical multimodal image_url parts using build_user_content, filters availability with filter_available_image_attachments, and rewrites URLs via llm_user_parts.
- Image worker previously assembled a text-only user prompt. Its tool trace records each SD tool and a bounded result preview.
- Attachment ownership is represented by conversation_id and message_id; both must match the source turn.
- SD tool result URLs are not vision input. Therefore the current feature can never claim the generated output was visually inspected.
- The evaluation will use deterministic mocks. Its durations/call counts describe the harness only, not production LLM performance.
