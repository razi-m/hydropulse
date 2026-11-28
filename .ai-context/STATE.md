# Current state

Maintained by the integration coordinator (Claude) in the integration workspace. Codex may add or update **its own** rows in "Active claims" only (AgentRules §6.3).

- **Current objective:** HydroPulse (Datanyx '26, PS #1705). Phase 0 approved (revision 4). **Dual-agent framework (WF-01) and PA-00…PA-07 approved by the user, 2026-11-28.**
- **Current milestone:** M0 complete; workspace setup done (WF-02/03/04). **M1A not started.**
- **Git:** integration branch `master`:
  - `cfe23da`: framework docs;
  - `e115e52`: setup records;
  - then the `master` commit after `e115e52` titled "Raw dataset protection: read-only originals, T-RAW-RO, download directory".
  
  Both worktrees stay at `cfe23da` until an authorized integration checkpoint.
- **Workspaces:**
  - integration: `D:\Projects\Datanyx'26` [`master`], **authoritative** for `.ai-context/*` and `docs/TRACKER.md`;
  - Claude: `D:\Projects\HydroPulse-Claude` [`claude/implementation`];
  - Codex: `D:\Projects\HydroPulse-Codex` [`codex/implementation`].
  
  Both worktrees start at `cfe23da`. Their `.ai-context` copies are snapshots.
- **Last verified progress:**
  - Both NWDP CSVs are in `ml/data/raw/` (MD5s verified).
  - Research pass 1 is in `docs/ActionSources.md`.
  - Supabase pooler reachable over TCP (login untested).
- **Dependency status:**
  - WF-02, WF-03 and WF-04 are done. WF-04 is credential-free: Claude's `ml/.env` holds only `HYDROPULSE_RAW_DIR`, and Codex has no `.env`.
  - WF-05 (Codex review) is pending; the handoff is OPEN.
  - WF-06 (assignment) needs user approval.
  - M1A-01 and the research track depend on WF-06 (PA-00).
- **Raw-data protection:** M1A-01 requirements and the T-RAW-RO gate test are added. M1C-00 (download-directory configuration) must be approved before M1C-02. No filesystem permissions were changed.
- **Contract versions:** CT-01…CT-09 are all `draft` (registry: `docs/TRD.md` §15). CT-01 and CT-03 drafting may start after the M1A gate (PA-06).
- **Latest integration checkpoint:** `cfe23da`.
- **Blockers:**
  - WF-05 Codex review, then WF-06 user approval.
  - S-00 waived (a security condition at M1C, before credentials enter any worktree).
  - P0-09 judging criteria unknown.

## Active claims

| Task | Agent | Claimed | Stage | Scope (paths) | Notes |
| --- | --- | --- | --- | --- | --- |
| — | — | — | — | — | No implementation task claimed |

Stage values: `claimed` → `implemented-local` → `tests-passed-local` → `reviewed` → `integrated` (AgentRules §6.2).
