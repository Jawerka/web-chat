# Plan

Keep the existing in-process architecture. Add a small scoped-input preparation path in SubagentRunner, reuse media availability and URL conversion helpers, and record safe warnings in the folded result. Add Russian image status formatting from tool trace. Add fixed JSON fixtures and an offline evaluation harness/document. No schema migration or concurrency change is needed.
