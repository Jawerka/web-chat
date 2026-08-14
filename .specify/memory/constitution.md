<!--
Sync Impact Report
- Version change: (template placeholders) → 1.0.0
- Modified principles: all template slots replaced with web-chat articles
  (Library-First / CLI / Test-First / Integration Testing / Observability
  were not adopted; they belong to other products)
- Added sections: Constraints, SDD Workflow
- Removed sections: none of the required template headings
- Follow-up TODOs: none
-->

# web-chat Constitution

## Core Principles

### I. Specification as Source of Truth

A change to product behavior MUST start in `specs/` (`spec.md`, and
`plan.md` / `tasks.md` when the how or the steps change). Application
code is an expression of the spec. A patch that bypasses the spec is
FORBIDDEN. If code and spec disagree during an as-is snapshot feature,
the spec MUST be corrected to match the running system, not the reverse.
Unclarity that changes scope, security, or UX MUST be marked
`[NEEDS CLARIFICATION: …]` (at most three in `/speckit-specify`);
otherwise choose a reasonable default and record it under Assumptions.

### II. As-Is Baseline for Snapshot Features

Registry features numbered as product snapshots (000–004 in the initial
rollout) MUST describe **actual** behavior of the running LAN stand, not
a desired redesign. Tech-debt refactors (AUDIT, further orchestrator or
`chat.js` splits) MUST NOT be smuggled into a snapshot spec. After the
baseline is closed, new work is a new feature on top of that baseline.

### III. LAN Single Operator (NON-NEGOTIABLE)

web-chat is a personal/office LAN tool for one operator (rarely a few
trusted accounts), not public SaaS. MUST NOT add microservices, a
separate SPA, message brokers, or internet-threat hardening that
degrades daily UX (chat → image → img2img → F5) without an explicit
owner request. UX wins over security theater. Path traversal protection,
trusted media URLs, and not leaking `.env` MUST remain. Weakening that
hygiene requires written owner confirmation. Auth, rate limits, and
proxy are optional for a single-operator LAN.

### IV. Layered Architecture

Dependencies MUST flow `api/ → services/ → integrations/ → db/`.
HTTP/WebSocket routers validate input and return codes; they MUST NOT
contain the LLM tool-calling loop. `integrations/` MUST NOT import
`api/`. Routers MUST NOT run raw SQL. WebSocket handlers call
`AgentOrchestrator`; tools used by chat run in-process via
`ToolExecutor`. The in-process MCP server on port 8091 is for **external**
clients, not for the chat process calling itself over the network.

### V. No Base64 in the LLM Context (NON-NEGOTIABLE)

Images and files MUST reach the LLM as HTTP URLs
(`PUBLIC_BASE_URL` or `PUBLIC_BASE_URL_VPN` + `/media/asset/{id}/llm`),
never as inline base64. Assistant replies MUST NOT embed markdown
images `![](url)`; images live in `content_json` and WebSocket `image`
events. `PUBLIC_BASE_URL` MUST match the URL in the operator's browser.

### VI. Tests on Behavior Change

Strict red-green TDD is NOT required. Any change of observable behavior
MUST add or update pytest coverage using HANDBOOK §14.4 isolation:
temporary SQLite, conversation titles prefixed `[pytest]`, never
`configure_database()` against production, never live cleanup on
production without explicit env flags. As-is snapshot features MUST NOT
rewrite tests. A later refactor MUST keep existing agent/WS/gallery
tests green.

### VII. Language Split

User-facing agent replies, SDD artifacts under `specs/`, and module
docstrings MUST be Russian. Code identifiers, JSON field names, enums,
examples in API contracts, and commit messages MUST be English.
`[NEEDS CLARIFICATION: …]` questions MUST be in Russian.

### VIII. Operational Simplicity

MUST NOT restart or reconfigure LLM or SD WebUI hosts as part of a
web-chat change. Database schema changes MUST go through Alembic (Postgres)
or the project's SQLite migrate path — never ad-hoc SQL against prod.
Scope stays a home/office LAN stand. After code or `.env` changes, restart
only `web-chat` via `./restart.sh` (or `restart.sh dev`).

### IX. One Active Feature

The active feature directory is `.specify/feature.json` →
`feature_directory` (or `SPECIFY_FEATURE_DIRECTORY`). MUST NOT start the
next registry feature until the current one's required tasks are `[X]`
and `quickstart.md` acceptance has been run. `feature.json` is checkout
state and MUST NOT be treated as a shared artifact. Without git, MUST NOT
create branches; spec directories are `specs/NNN-slug/`.

## Constraints

- Constitution conflicts are CRITICAL: fix spec/plan/tasks, do not
  silently amend this file during a feature.
- `/speckit-constitution` updates governance files only; it MUST NOT
  implement features.
- Secrets stay in `.env` (never commit, never dump the whole file).
- Read names of variables from `.env.example`.
- Production pytest MUST NOT set `WEB_CHAT_TEST_CLEANUP_LIVE=1` without
  a separate dev instance.
- Agent system prompts: canonical text in `docs/Sys-prompt.md`, then
  `app/db/seed.py` / `app/db/migrate.py`.
- JSON API/CLI contracts: localized `title`/`description` allowed;
  field names, enums, and examples stay English.

## SDD Workflow

Cycle: constitution → specify → clarify? → plan → tasks → analyze? →
implement → quickstart → next registry feature.

Each `/speckit-*` command MUST end with a **Следующий этап** section
taken from `.specify/memory/next-steps.md`. Read the matching
`.cursor/skills/speckit-*/SKILL.md` before the command; run
`.specify/scripts/bash/*.sh` with `--json` from the repo root. Slash
commands in Cursor use a hyphen (`/speckit-specify`). Commits happen
only on explicit user request. Analyze is read-only. Converge is
append-only on `tasks.md`. Implement stops on incomplete checklists
until the user says proceed. Coordinator/worker parallel limit on this
host: 1–2.

## Governance

This constitution supersedes ad-hoc practice and leftover docs that
conflict with it. HANDBOOK.md remains the human architecture guide;
when product behavior changes, update the spec first, then code, then
HANDBOOK in the same change.

Amendments: change this file via `/speckit-constitution` (or an explicit
owner request). Sync `.specify/memory/constitution.md` and
`specs/memory/constitution.md`. Versioning: MAJOR for removed/redefined
principles; MINOR for new principles or material expansion; PATCH for
wording. RATIFICATION_DATE stays the original adoption date.
LAST_AMENDED_DATE is the date of the amendment.

Compliance: `/speckit-plan` and `/speckit-analyze` MUST run the
constitution check. A violation without justification is an ERROR, not a
note. Reviews of code changes MUST reject patches that skip `specs/`
for behavior changes.

**Version**: 1.0.0 | **Ratified**: 2026-08-14 | **Last Amended**: 2026-08-14
