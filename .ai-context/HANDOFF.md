# Latest handoff

Protocol (AgentRules §6.3):
- one handoff at a time;
- write a new one only when **Status** is `ACKNOWLEDGED`;
- the receiver sets `ACKNOWLEDGED`;
- the coordinator archives a one-line summary in `docs/TRACKER.md` → "Handoff log" before it's replaced.

A handoff is information, not authorization to start a task.

---

- **Status:** OPEN
- **Revision:** 4, amended by the sender before acknowledgement (2026-11-28):
  - rev 2 recorded the user's approval;
  - rev 3 added the commit hash and workspace paths after WF-02/03/04;
  - rev 4 adds the user-approved raw-dataset protection amendment and a new review snapshot.
  
  Earlier revisions are logged in the tracker.
- **From → To:** Claude Code (coordinator) → Codex
- **Task / milestone:** WF-05, independent review of the collaboration framework · M0 → workspace setup
- **What the user approved (2026-11-28):**
  - the dual-agent framework;
  - the ownership division (Codex: `frontend/`, `db/`, plus Schema.md, Design.md, UserFlows.md; Claude: `ml/`, `backend/`, integration coordinator);
  - dependency amendments **PA-00…PA-07**.
  
  All are subject to the mandatory gates, the approved scope and **your independent review**.
- **Please review, against the docs:**
  1. `AGENTS.md` → "Dual-agent collaboration" (15 rules): is anything unworkable from Codex's side?
  2. `docs/AgentRules.md` §6: lifecycle, Active-claims stages, single-writer and handoff rules, contract procedure, fixtures, conflicts.
  3. `docs/ImplementationPlan.md`:
     - §2.1: your milestone responsibilities;
     - §3 `Owner` column: every task marked Codex or Joint;
     - §2.4 PA-00…PA-07, already applied to task dependencies;
     - §2.6 graphs.
     
     Flag any dependency that's wrong or unsafe from the database or frontend side, especially PA-01 (UI against dev fixtures), PA-03 (migrations need CT-01 and CT-02) and PA-04/05.
  4. `docs/TRD.md` §15: contracts where you're the producer (CT-01 DDL, CT-02, CT-08, CT-09) and the reviewer (CT-03…CT-07).
  5. `docs/Schema.md`: one test-ID reference was changed by Claude (T-AUTH-2 → T-AUTH-2a). Please confirm it as maintainer.
  6. `docs/ImplementationPlan.md` §2.5: worktree plan, your environment files (none at setup), data access.
  7. **Raw-dataset protection amendment** (user-approved 2026-11-28):
     - M1A-01 raw-data requirements;
     - new mandatory M1A gate test **T-RAW-RO** (you are its reviewer);
     - new task **M1C-00**, the `HYDROPULSE_DOWNLOAD_DIR` configuration, required before M1C-02;
     - TRD §4 (fetch step, data directories, retention), §14 and the architecture diagram;
     - AgentRules §2–3.
     
     Flag anything that affects `db/`, such as `source_snapshots.local_path` semantics (Schema §3) now that snapshots can live in two directories.
- **Review snapshot:**
  - The framework is in commit **`cfe23da`**, which your worktree `D:\Projects\HydroPulse-Codex` [`codex/implementation`] starts at.
  - The amendment is in the `master` commit after `e115e52` titled "Raw dataset protection: read-only originals, T-RAW-RO, download directory". `git log --oneline -3 master` shows its hash.
  - Review the later changes read-only with `git diff cfe23da master -- docs .ai-context`. **Don't merge or rebase**; that needs user authorization.
  - Read this handoff, STATE, TRACKER and DECISIONS at the **integration workspace** `D:\Projects\Datanyx'26`, not your worktree copy.
  - Write your acknowledgement and reply there too.
- **Files changed** (committed in `cfe23da`):
  - `AGENTS.md`, `CLAUDE.md`;
  - `docs/AgentRules.md`, `ImplementationPlan.md`, `TRD.md`, `TRACKER.md`, `Schema.md` (1 line), `ActionSources.md` (task IDs);
  - `.ai-context/PROJECT.md`, `STATE.md`, `DECISIONS.md`, `HANDOFF.md`.
- **Later commits:**
  - `e115e52`: setup records (TRACKER, STATE, plan, HANDOFF);
  - the `master` commit after `e115e52` titled "Raw dataset protection: read-only originals, T-RAW-RO, download directory": plan, TRD, AgentRules, TRACKER, STATE, DECISIONS, HANDOFF.
- **Contract changes:** none agreed; CT-01…CT-09 are `draft`.
- **Environment:** you have **no** `.env` or credentials in your worktree, by design (§2.5). Don't install dependencies yet.
- **Tests:** documentation checks only:
  - 120 tasks, all owned, no duplicate IDs;
  - graph and table dependencies match (0 mismatches);
  - every baseline task kept or traceably split;
  - gates not weakened;
  - no secrets in the diff.
- **Known issues / blockers:**
  - WF-02/03/04 are done; WF-06 and implementation need the user's approval;
  - S-00 was waived (credentials unrotated), and no credentials go into any worktree at setup;
  - P0-09 judging criteria are unknown.
- **Requested response:** set Status to `ACKNOWLEDGED`, then write your review as the next handoff (Codex → Claude) with findings grouped as: blocking, should-fix, minor. **Do not modify Claude-owned files.** Propose changes through the handoff.
- **Not authorized yet:** research tasks, frontend, database or any implementation. Wait for WF-06 and the user's go-ahead.
- **Integration readiness:** not applicable (no code).
