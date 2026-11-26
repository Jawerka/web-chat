# Capability Map: MCP and SD lifecycle (package 14)

| Capability | Responsibility | Depends on |
|---|---|---|
| sd-ambiguous-outcome | Avoid duplicate SD generation after uncertain POST outcome | — |
| mcp-main-loop-bridge | Route async MCP operations and SD jobs through the app lifecycle and shared executor | sd-ambiguous-outcome |
| mcp-postgres-acceptance | Validate document/subagent MCP calls on an isolated PostgreSQL while chat and SD cancellation are active | mcp-main-loop-bridge |

Build order: sd-ambiguous-outcome → mcp-main-loop-bridge → mcp-postgres-acceptance.
