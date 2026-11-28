# Current state

Maintained by the integration coordinator (Claude) in the integration workspace. Codex may add or update **its own** rows in "Active claims" only (AgentRules §6.3).

- **Current objective:** HydroPulse (Datanyx '26, PS #1705). Phase 0 approved (revision 4). **Dual-agent framework (WF-01) and PA-00…PA-07 approved by the user, 2026-11-28.**
- **Current milestone:** M0 complete; workspace setup pending. **M1A not started.**
- **Git:** integration branch `master`, HEAD `cc3e9bd` (Phase 0 baseline, verified 2026-11-28). The framework docs are uncommitted, waiting for WF-02 authorization. No other branches or worktrees exist.
- **Last verified progress:**
  - Both NWDP CSVs are in `ml/data/raw/` (MD5s verified).
  - Research pass 1 is in `docs/ActionSources.md`.
  - Supabase pooler reachable over TCP (login untested).
- **Dependency status:**
  - WF-02 (commit) → WF-03 (worktrees) → WF-04 (data path; **no credentials**) and WF-05 (Codex acknowledgement) → WF-06 (assignment). All await user authorization.
  - M1A-01 and the research track depend on WF-06 (PA-00).
- **Contract versions:** CT-01…CT-09 are all `draft` (registry: `docs/TRD.md` §15). CT-01 and CT-03 drafting may start after the M1A gate (PA-06).
- **Latest integration checkpoint:** `cc3e9bd`.
- **Blockers:**
  - Workspace setup authorization (WF-02, WF-03).
  - S-00 waived (a security condition at M1C, before credentials enter any worktree).
  - P0-09 judging criteria unknown.

## Active claims

| Task | Agent | Claimed | Stage | Scope (paths) | Notes |
| --- | --- | --- | --- | --- | --- |
| — | — | — | — | — | No implementation task claimed |

Stage values: `claimed` → `implemented-local` → `tests-passed-local` → `reviewed` → `integrated` (AgentRules §6.2).
