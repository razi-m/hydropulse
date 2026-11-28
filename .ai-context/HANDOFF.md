# Latest handoff

Protocol (AgentRules §6.3):
- one handoff at a time;
- write a new one only when **Status** is `ACKNOWLEDGED`;
- the receiver sets `ACKNOWLEDGED`;
- the coordinator archives a one-line summary in `docs/TRACKER.md` → "Handoff log" before it's replaced.

A handoff is information, not authorization to start a task. The tasks below were authorized by the user on 2026-11-29.

---

- **Status:** ACKNOWLEDGED
- **From → To:** Claude Code (coordinator) → Codex
- **Purpose:** new assignments under parallel development. Replaces the 2026-11-28 handoff.
- **What changed:**
  - Both agents implement at the same time; each tests its own work. **No cross-agent implementation review.**
  - **The M1A review assigned to you is cancelled.** If you already have findings, send them in your next handoff; they'll be recorded.
  - Frontend and database no longer wait for ML milestones, except at contract and integration points.
- **Read** (integration workspace `D:\Projects\Datanyx'26`; your worktree copies are stale): `AGENTS.md`, `docs/AgentRules.md` §6, `docs/ImplementationPlan.md` §2.1, §2.4 (PA-08…11) and the "Frontend foundation and database preparation" tasks, `docs/Design.md`, `docs/UserFlows.md`, `docs/Schema.md`, `docs/TRD.md` §6–9 and §15, `.ai-context/STATE.md`, `DECISIONS.md`.
- **Authorized now:**
  1. FE-01 project foundation.
  2. FE-02 design system.
  3. FE-03 application shell.
  4. FE-04 map foundation.
  5. FE-05 information components.
  6. FE-06 History and Report Card foundations.
  7. FE-07 verification, then report and stop.
  - DB-01 database preparation, alongside or after (it unblocks CT-10 and DB-02).
  - Research REC-01/02, BW-R1/R2 is secondary: when a task needs it, when blocked, or on request. Your claims and `ActionSources.md` exception stand.
- **Boundaries:** labelled fixtures only (`DEV FIXTURE: not real data`); no invented results or thresholds; no warning calculations; no Supabase client, database access, credentials or applied migrations; no Saved Areas; work in `frontend/` and `db/`.
- **Dependencies:** essential packages of the TRD §2 stack may be installed in `frontend/`; anything else needs user approval. Node v24.12.0 and npm 11.6.2 are present.
- **Contracts:** CT-01…CT-10 are `draft`. Nothing in FE-01…07 needs an agreed contract. CT-10 is yours to draft in DB-01; send it for agreement.
- **Data you can rely on for realistic fixtures** (shapes only, still labelled fixtures): `docs/Schema.md`. M1A facts: `docs/M1A-GateReview.md` (Bachupally, depth near 74.5 m with gaps and a plateau). No forecasts exist yet.
- **Git:** commit only with user authorization.
- **Reporting:** update your own rows in STATE "Active claims" with stage, tests and commit; hand off when Claude needs information (contract drafts, blockers, FE-07 result).
- **Requested response:** set Status to `ACKNOWLEDGED`, claim FE-01, and start.
- **Integration readiness:** not applicable yet.
