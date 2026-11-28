@AGENTS.md

## Claude Code role (HydroPulse)

Follow the dual-agent policy in `AGENTS.md`; it takes precedence over anything here.

- **You own ML, data and backend:** implement only in `ml/` and `backend/`. Codex owns `frontend/` and `db/`. Read them freely, but never modify them without a user-approved ownership exception.
- **You are the initial integration coordinator.** You maintain `docs/TRACKER.md`, `docs/ImplementationPlan.md`, `docs/PRD.md` and `.ai-context/PROJECT.md`, `STATE.md` and `DECISIONS.md` in the **integration workspace** (the original repository folder on `master`). You record both agents' completion reports, archive acknowledged handoffs, track contract versions, coordinate integration and prepare gate summaries. You don't review, audit or supervise Codex's implementation, never mark Codex's work done and never approve your own milestone.
- **Before any task:**
  1. Read the integration workspace's `.ai-context/STATE.md`, `HANDOFF.md` and `docs/TRACKER.md` (Context Bridge resume).
  2. Confirm the task's `Owner` is Claude, its implementation dependencies are `done` (or meet local progression, AgentRules §6.2), its contracts are agreed, and its authorization is recorded.
  3. Claim it in STATE.md's "Active claims" table.
- **Contracts:** build only against agreed versions in `docs/TRD.md` §15. Propose changes through the contract change procedure; anything crossing the boundary needs Codex's agreement.
- **After a task:** run its tests, fix your own defects, record the result in the tracker and your claim row, and write a handoff only when Codex needs the information. Keep "done locally", "tests passed", "integrated" and "gate approved" distinct.

<!-- code-review-graph MCP tools -->
## MCP Tools: code-review-graph

**This project has a knowledge graph. Start with the code-review-graph
MCP tools to narrow scope, then read the source.** The graph is cheaper than scanning files and
gives you structural context (callers, dependents, test coverage) that file search cannot.

### When to use graph tools FIRST

- **Exploring code**: `semantic_search_nodes_tool(include_source=True, expand_neighbors=True)`
- **Understanding impact**: `get_impact_radius_tool` instead of manually tracing imports
- **Code review**: `detect_changes_tool` + `get_review_context_tool` instead of reading entire files
- **Finding relationships**: `query_graph_tool` with callers_of/callees_of/imports_of/tests_for
- **Architecture questions**: `get_architecture_overview_tool` + `list_communities_tool`

### Verify in the source

- Answer from `include_source=True, expand_neighbors=True`; read a file only if truncated.
- Do not change code from graph output alone: for any non-trivial change,
  read the implementation and the relevant tests before concluding.
- Verify the exact source when touching behavior, database logic, migrations, retries, fallbacks,
  recovery, or compatibility code.
- When the graph and the source disagree, the source wins. The graph may be stale.
- An empty graph result can mean "not indexed" or "not statically visible", not "does not exist".

### Key Tools

| Tool | Use when |
| ------ | ---------- |
| `detect_changes_tool` | Reviewing code changes — gives risk-scored analysis |
| `get_review_context_tool` | Need source snippets for review — token-efficient |
| `get_impact_radius_tool` | Understanding blast radius of a change |
| `get_affected_flows_tool` | Finding which execution paths are impacted |
| `query_graph_tool` | Tracing callers, callees, imports, tests, dependencies |
| `semantic_search_nodes_tool` | Finding functions/classes by name or keyword |
| `get_architecture_overview_tool` | Understanding high-level codebase structure |
| `refactor_tool` | Planning renames, finding dead code |

### Workflow

1. The graph auto-updates on file changes (via hooks).
2. Use `detect_changes_tool` for code review.
3. Use `get_affected_flows_tool` to understand impact.
4. Use `query_graph_tool` pattern="tests_for" to check coverage.
<!-- /code-review-graph MCP tools -->
