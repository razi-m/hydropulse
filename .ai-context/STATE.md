# Current state

Maintained by the integration coordinator (Claude) in the integration workspace. Codex may add or update **its own** rows in "Active claims" only (AgentRules §6.3).

- **Current objective:** HydroPulse (Datanyx '26, PS #1705). Phase 0 approved (revision 4). **Parallel development** since 2026-11-29 (AgentRules §6.6).
- **Claude track:** **M1A approved and integrated** (2026-11-29). **M1B at its gate** (2026-11-29): implemented, tests passed locally, release gate failed, awaiting the user. Not integrated. M1C not authorized.
- **Codex track:** **FE-01…FE-07 and DB-01 authorized**; frontend adoption `1dac2e3` reported (not integrated; reconciliation awaits the user); research (REC-01/02, BW-R1/R2) secondary.
- **Git:** `master` holds the integrated M1A implementation (merge `cd3d807`) and documentation. `claude/implementation` is at `76328d6` (M1B, not merged). `codex/implementation` is at `1dac2e3`; read docs from the integration workspace.
- **Workspaces:**
  - integration: `D:\Projects\Datanyx'26` [`master`], **authoritative** for `AGENTS.md`, `docs/` and `.ai-context/*`;
  - Claude: `D:\Projects\HydroPulse-Claude` [`claude/implementation`];
  - Codex: `D:\Projects\HydroPulse-Codex` [`codex/implementation`].
- **Last verified progress:** 237 tests pass on `claude/implementation` `76328d6` (Python 3.11.9 venv, `ml/.venv`); 122 on integrated `master` code.
- **Contract versions:** CT-01…CT-10 are all `draft` (TRD §15). CT-10 may be drafted now (DB-01).
- **Blockers:** Claude waits for the M1B gate decision; none for FE work. Later: coordinate verification (D5), credential rotation before database access, P0-09.

## Active claims

| Task | Agent | Claimed | Stage | Scope (paths) | Notes |
| --- | --- | --- | --- | --- | --- |
| M1A-01 | Claude | 2026-11-28 | integrated | `D:\Projects\HydroPulse-Claude\ml\` | Commit `d302a22` (loader later changed in `05fd552`); M1A approved; `cd3d807` |
| M1A-02 | Claude | 2026-11-28 | integrated | `D:\Projects\HydroPulse-Claude\ml\` | `05fd552`; M1A approved; `cd3d807` |
| M1A-03, T-DATA | Claude | 2026-11-29 | integrated | `D:\Projects\HydroPulse-Claude\ml\` | `87513e8`; M1A approved; `cd3d807` |
| M1A-04, T-LOCAL, T-RAW-RO | Claude | 2026-11-29 | integrated | `D:\Projects\HydroPulse-Claude\ml\` | `b9845c3`; M1A approved; `cd3d807` |
| M1A-05 | Claude | 2026-11-29 | integrated | `docs/` | Decisions approved |
| M1B-01…07, T-ML | Claude | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Claude\ml\` | `76328d6`; [report](../docs/M1B-EvaluationReport.md); awaiting gate decision |
| FE-01 through FE-07 (adoption) | Codex | 2026-11-29 | tests-passed-local | `D:\Projects\HydroPulse-Codex\frontend\` | `1dac2e3`: adoption only. Locked install, dev/build/preview and desktop/mobile smoke passed. FE-01 through FE-07 product criteria pending reconciliation |
| REC-01 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| REC-02 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R1 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |
| BW-R2 | Codex | 2026-11-28 | claimed | `docs/ActionSources.md` | WF-06 research evidence |

Stage values: `claimed` → `implemented-local` → `tests-passed-local` → `integrated` (`reviewed` only on user request) (AgentRules §6.2).
