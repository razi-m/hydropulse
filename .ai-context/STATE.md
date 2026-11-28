# Current state

Maintained by the integration coordinator (Claude) in the integration workspace. Codex may add or update **its own** rows in "Active claims" only (AgentRules §6.3).

- **Current objective:** HydroPulse (Datanyx '26, PS #1705). Phase 0 approved (revision 4). **Parallel development** since 2026-11-29 (AgentRules §6.6).
- **Claude track:** M1A complete locally and **at its gate**, waiting for the user's decisions D1–D8 and approval. M1B not authorized.
- **Codex track:** **FE-01…FE-07 and DB-01 authorized**, ready to start; research (REC-01/02, BW-R1/R2) secondary. M1A review cancelled.
- **Git:** `master` holds documentation; the latest commit is "Parallel development tracks: remove cross-agent review, add frontend foundation" on top of `c47baee`. `claude/implementation` is at `b9845c3`; `codex/implementation` is at `bdb963f` (its copies of the docs are **stale**: read them from the integration workspace). Implementation isn't merged into `master`.
- **Workspaces:**
  - integration: `D:\Projects\Datanyx'26` [`master`], **authoritative** for `AGENTS.md`, `docs/` and `.ai-context/*`;
  - Claude: `D:\Projects\HydroPulse-Claude` [`claude/implementation`];
  - Codex: `D:\Projects\HydroPulse-Codex` [`codex/implementation`].
- **Last verified progress:** M1A: 121 tests pass, including the full real-data run (`docs/M1A-GateReview.md`).
- **Contract versions:** CT-01…CT-10 are all `draft` (TRD §15). CT-10 may be drafted now (DB-01).
- **Blockers:** Claude: M1A gate. Codex: none for FE-01…07 and DB-01. Later: credential rotation before database access; P0-09 judging criteria unknown.

## Active claims

| Task | Agent | Claimed | Stage | Scope (paths) | Notes |
| --- | --- | --- | --- | --- | --- |
| M1A-01 | Claude | 2026-11-28 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | Commit `d302a22` (loader later changed in `05fd552`); at M1A gate |
| M1A-02 | Claude | 2026-11-28 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | `05fd552`; at M1A gate |
| M1A-03, T-DATA | Claude | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | `87513e8`; at M1A gate |
| M1A-04, T-LOCAL, T-RAW-RO | Claude | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | `b9845c3`; at M1A gate |
| M1A-05 | Claude | 2026-11-29 | implemented-local | `docs/` | Recommendations; user approval pending |
| REC-01 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| REC-02 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R1 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R2 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |

Stage values: `claimed` → `implemented-local` → `tests-passed-local` → `integrated` (`reviewed` only on user request) (AgentRules §6.2).
