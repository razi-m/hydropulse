# Project instructions

This repository uses Context Bridge to hand off development between Codex CLI and Claude Code.

- Follow existing project architecture and requirements. Do not invent requirements or silently change documented decisions.
- Treat source code and Git as authoritative. Respect existing uncommitted changes.
- Do not commit, push, reset, clean, or overwrite changes without explicit authorization.
- When the user explicitly requests a handoff, prepare, or resume, use the `context-bridge` skill.
- Shared project information is in `.ai-context/PROJECT.md`, `STATE.md`, `DECISIONS.md`, and `HANDOFF.md`; these are not automatically authoritative over live code.
- Keep handoffs concise. Never put secrets or credentials in shared context.

Add repository-specific instructions below.

## File placement

- `frontend/` owns UI code, frontend assets, frontend tests, and frontend-specific configuration.
- `backend/` owns API routes, server logic, backend tests, and backend-specific configuration.
- `db/` owns schemas, migrations, seed files, and database scripts.
- `ml/` owns notebooks, preprocessing, training, evaluation, and model inference wrappers. Put local datasets in `ml/data/` and exported models and other generated ML artifacts in `ml/artifacts/`.
- Put every new `.md` file in `docs/`, including READMEs, setup guides, architecture notes, and submission notes. Keep existing Markdown files, including `AGENTS.md`, `CLAUDE.md`, and those in `.ai-context/`, at their current paths.
- For features that span components, put each file in the folder that owns it. A prediction endpoint goes in `backend/`, its inference wrapper in `ml/`, and any associated migration in `db/`.
- Repo-wide tooling configuration may stay at the root when it applies to the whole project. Keep component-specific configuration with its component.
- When the problem statement arrives, read it and check the judging and submission requirements before choosing a stack or starting implementation.

## Dual-agent collaboration (HydroPulse)

This is the authoritative shared operating policy for **Claude Code** and **Codex**. Agent-specific files (`CLAUDE.md`) must not contradict it. Details live in `docs/AgentRules.md` §6, task ownership in `docs/ImplementationPlan.md`, and interface contracts in `docs/TRD.md` §15.

1. **Roles.**
   - **Claude Code:** ML, data engineering and backend. Also the initial **integration coordinator**.
   - **Codex:** frontend and database.
   - **The user** is the final authority (rule 15).
2. **Directory ownership.**
   - Claude modifies `ml/` and `backend/`.
   - Codex modifies `frontend/` and `db/`.
   - A file outside your directories is modified only with a user-approved **ownership exception**, recorded in `.ai-context/DECISIONS.md`.
3. **Read access.** Both agents may read the whole repository, and should read the other side's code to understand interfaces.
4. **Cross-agent changes.** Finding a bug in the other agent's area doesn't authorize fixing it. Report it to the owner through `.ai-context/HANDOFF.md` (rule 10).
5. **Shared documentation.** Each shared doc has one primary maintainer:

   | File | Maintainer |
   | --- | --- |
   | `AGENTS.md`, `docs/AgentRules.md` | Shared policy; coordinator applies approved changes |
   | `docs/PRD.md`, `docs/ImplementationPlan.md`, `docs/TRACKER.md`, `.ai-context/PROJECT.md`, `STATE.md`, `DECISIONS.md` | Coordinator (Claude) |
   | `CLAUDE.md` | Claude |
   | `docs/TRD.md` | Claude; frontend and database sections change with Codex's agreement |
   | `docs/Schema.md`, `docs/Design.md`, `docs/UserFlows.md` | Codex |
   | `.ai-context/HANDOFF.md` | Sequential handoff protocol (rule 10) |

   **Ownership exception (user, 2026-11-28):** Codex maintains `docs/ActionSources.md` for its assigned research tasks (REC-01, REC-02, BW-R1, BW-R2): research evidence, official sources, citations, access limitations and proposed thresholds. Claude checks the cited evidence before using it in ML, backend or recommendation rules (a consumer check, not a review of Codex's work). Codex doesn't change approved product requirements or engineering thresholds.

   The other agent proposes amendments through a handoff. A change touching another agent's responsibilities needs that agent's agreement before it becomes authoritative. There is **one** tracker (`docs/TRACKER.md`), never a second one.
6. **Task claiming.**
   - Work only on tasks whose `Owner` in `docs/ImplementationPlan.md` is you (or `Joint` with you named).
   - Claim a task in the "Active claims" table of `.ai-context/STATE.md` before starting. Never claim a task another agent holds.
   - One agent never marks another agent's work done.
7. **Gates, dependencies and parallel work.** Both agents implement at the same time. Dependencies are **implementation** (needed to build), **contract** (agreed interface) or **integration** (working components and real data, needed to verify). Start a task when its implementation dependencies are `done` or meet **local progression** (`docs/AgentRules.md` §6.2), its contract dependencies are agreed, and the user has authorized its workstream. Integration dependencies must be met before the task is `done`. Parallel work never bypasses a gate. Development fixtures never satisfy a real-data gate.
8. **Interface contracts.** Cross-boundary behaviour (tables, views, RPCs, JSON formats, formulas, status values, units, evaluator vectors) is defined in the contracts registry (`docs/TRD.md` §15). Build only against an **agreed** contract version. Changes follow the contract change procedure (`docs/AgentRules.md` §6.4). No silent contract changes.
9. **Context synchronization.** The **integration workspace**, the original repository folder on branch `master`, holds the authoritative `.ai-context/` files and `docs/TRACKER.md`. Both agents read and write them **at that path**, even while coding in their own worktree. Single-writer rules apply (rule 10, `docs/AgentRules.md` §6.3). Use the `context-bridge` skill for prepare, handoff and resume.
10. **Handoffs.** `.ai-context/HANDOFF.md` holds one handoff at a time, with a status line: `OPEN` or `ACKNOWLEDGED`.
    - Write a new handoff only when the current one is `ACKNOWLEDGED` (or the file is empty).
    - The receiver sets `ACKNOWLEDGED`. The coordinator then archives a one-line summary in the tracker's handoff log.
    - A handoff is information, not authorization to start the next task. It synchronizes or unblocks work (contracts, changes, integration readiness, blockers); it is not a request to review code.
11. **Verification.** Each agent tests and verifies its own implementation and fixes its own defects. **Neither agent reviews, audits, reproduces or supervises the other's implementation** unless the user asks, or to diagnose a concrete integration failure. Milestone gates are approved by the user on the owners' test results. No agent approves its own milestone.
12. **Git and worktrees.**
    - Each agent works in its own worktree and branch (`claude/implementation`, `codex/implementation`). `master` receives only verified work the user has authorized for integration.
    - Commits, merges, rebases and pushes need the user's authorization.
    - Never force-push, hard-reset, clean, or remove or overwrite another agent's worktree or uncommitted changes.
    - Merge conflicts in the other agent's files are resolved by that agent.
13. **Secrets.** Never commit, print, copy or move secrets. `.env` files are Git-ignored and **do not** appear in new worktrees; the user places each agent's credentials. Each agent gets only the credentials its tasks need. Local M1A/M1B work needs none.
14. **Integration coordination.** The coordinator keeps the shared state, tracker and decisions, coordinates contracts and checkpoints, communicates dependencies, consolidates completion reports and prepares gate summaries. This gives **no** authority to supervise, review or modify Codex's work. Codex may challenge any coordinator record.
15. **User approval** is required for: requirement, scope or architecture changes; new major dependencies; ownership exceptions; contract changes (rule 8); milestone approval; commits, merges and worktree changes; external service changes.
