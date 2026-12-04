# Memory Plugin Setup (`@modelcontextprotocol/server-memory`)

This document describes how persistent cross-session AI memory is configured and used for **Homework 2: Intelligent Customer Support System** (Task 7 in `TASKS.md`).

## 1. Plugin Chosen

- **AI Coding Tool:** Google Antigravity
- **Memory Plugin / MCP Server:** [`@modelcontextprotocol/server-memory`](https://github.com/modelcontextprotocol/servers/tree/main/src/memory) (official Model Context Protocol knowledge-graph memory server)
- **Storage Backend:** Project-local newline-delimited JSON file at `homework-2/.memory/memory.jsonl` (committed to the `homework-2-submission` branch with zero secrets and zero machine-local absolute paths).

## 2. Installation & Configuration

### Prerequisites
- Node.js 20+ and `npx` available in `PATH`

### Step 1: Pre-cache the MCP Server Package
```bash
npx --yes --package=@modelcontextprotocol/server-memory node -e "console.log('memory-mcp-ready')"
```

### Step 2: Register the MCP Server in Antigravity
Add the `memory` server entry to your Antigravity MCP config (`~/.gemini/config/mcp_config.json`), replacing `<PATH_TO_REPO>` with your local clone path:

```json
{
  "mcpServers": {
    "memory": {
      "command": "cmd",
      "args": [
        "/c",
        "npx",
        "-y",
        "@modelcontextprotocol/server-memory"
      ],
      "env": {
        "MEMORY_FILE_PATH": "<PATH_TO_REPO>/homework-2/.memory/memory.jsonl"
      }
    }
  }
}
```

*(On macOS/Linux, set `"command": "npx"` and `"args": ["-y", "@modelcontextprotocol/server-memory"]`.)*

### Step 3: Reload / Verify in Antigravity
1. Open **Additional Options (...) > MCP Servers** in Antigravity (or start a new chat session).
2. Confirm the `memory` server is listed as active with tools such as `read_graph`, `search_nodes`, `create_entities`, `add_observations`, and `create_relations`.

## 3. What Is Stored in Memory

The knowledge graph in `homework-2/.memory/memory.jsonl` tracks durable project context across sessions:

| Entity | Type | Purpose |
|---|---|---|
| `Homework2_Project` | `Project` | Scope, branch rules, author, links to spec & plan |
| `Homework2_TechStack` | `ArchitectureDecision` | FastAPI, SQLite WAL, React/Vite/TS, pytest, MCP memory |
| `Homework2_TicketModel` | `DataContract` | Exact Ticket fields, bounds, enums, HTTP 400 validation rule |
| `Homework2_ClassificationRules` | `BusinessLogic` | 6 categories, 4 priority rules, subject 2x weight, confidence range |
| `Homework2_ImportFormats` | `FeatureSpec` | CSV/JSON/XML parser rules, XXE protection, partial failure format |
| `Homework2_ImplementationPlan` | `PlanStatus` | Task 1–8 checklist updated after every session |
| `Homework2_WorkflowProtocol` | `Process` | Cross-session read/update protocol for separate task agents |
| `Homework2_RunAndTest` | `Operations` | Setup/run commands, verified runtime versions, and Task 5 benchmarks |
| `Homework2_PitfallsAndFixes` | `LessonsLearned` | Verified root causes and fixes (CSV line numbers, PUT override, Vite types, Windows sandbox) |

All 9 entities are connected by 8 explicit relations in `homework-2/.memory/memory.jsonl` and were updated incrementally across separate Antigravity sessions for Tasks 1–8.

## 4. Cross-Session Workflow

1. **Start of a new session:** Ask the agent to read the `memory` MCP graph (`read_graph` / `search_nodes`) instead of re-pasting the specification.
2. **During implementation:** Execute the next `PENDING` task from `Homework2_ImplementationPlan`.
3. **End of the session:** Persist newly discovered pitfalls, fixes, test counts, and updated task statuses back into `homework-2/.memory/memory.jsonl` using MCP `add_observations` / `create_entities`, then commit the updated `memory.jsonl`.

## 5. Privacy & Repository Hygiene

- No API keys, credentials, or personal data are stored in `homework-2/.memory/memory.jsonl`.
- All file paths stored inside `memory.jsonl` and `docs/memory-setup.md` are repository-relative (`homework-2/...`).
- Machine-local absolute paths exist only in the user's untracked `~/.gemini/config/mcp_config.json`.

## 6. Verification Evidence

Screenshots stored in `homework-2/docs/screenshots/`:
- `memory_plugin_active.png` — Antigravity MCP Servers panel showing `memory` active
- `memory_entries.png` — Knowledge graph entities/observations stored in `homework-2/.memory/memory.jsonl`
- `memory_recall.png` — Fresh Antigravity session recalling Homework 2 context directly from the `memory` MCP server
