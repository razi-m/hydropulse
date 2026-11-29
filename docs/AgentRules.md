# HydroPulse: Agent Rules

**Status: Approved, revision 4 (2026-11-28); §6 amended 2026-11-29 (parallel development).** §6 (dual-agent workflow) is a post-approval operational amendment, **approved by the user 2026-11-28**.

Rules for any agent (Claude Code, Codex CLI) or person working in this repository. They add to `AGENTS.md` and `CLAUDE.md`; where they conflict, the user's latest explicit instruction wins.

## 1. Operating rules

1. **Approval gate.** Start implementation only when all eight Phase 0 documents exist, have been reviewed as a set and have the user's approval, recorded in [TRACKER.md](TRACKER.md).
2. **Read first.** Before changing anything, read the applicable docs: PRD, TRD, Schema, ImplementationPlan, TRACKER and `.ai-context/DECISIONS.md`.
3. **Keep the tracker current.** Update `docs/TRACKER.md` after every project change, including doc revisions: task status, files modified, decisions, bugs, blockers, next actions.
4. **Preserve existing functionality** unless removal is explicitly justified and recorded.
5. **Prefer incremental changes.** Small, verifiable steps; one task at a time.
6. **Maintain backward compatibility** where possible: additive migrations, stable station and area IDs, no rewriting of issued records.
7. **Document architectural decisions before implementing them,** in the TRD or `.ai-context/DECISIONS.md`.
8. **Create implementation tasks before coding.** Each task has an ID, description, priority, dependency and status in ImplementationPlan.md.
9. **Validate assumptions before changing architecture,** against the real data, the provider's docs or a small spike.
10. **Keep project documents synchronized** with the implementation; if code and docs disagree, fix one of them in the same change.
11. **When requirements are unclear,** list the options and choose a scalable approach within the confirmed scope. Record significant unresolved choices for the user, marked **(proposal)**.
12. **Consider quality attributes every time:** security, performance, scalability, maintainability, accessibility and mobile responsiveness.
13. **Verify before claiming completion.** Report outcomes faithfully, including failed tests and skipped steps.
14. **Definition of done for an implementation task:** build, run the relevant tests, verify the feature works (functionally, in the running app or pipeline), then update the docs and the tracker.
15. **Own the outcome.** Take responsibility for product outcomes, verification and follow-through, including honest reporting of what is incomplete at the deadline.

## 2. Repository rules

- **File placement** (from `AGENTS.md`): UI in `frontend/`; pipeline orchestration, fetch, validation, publishing, alerts and scheduler scripts in `backend/`; cleaning, features, model, backtest and warning logic in `ml/`; migrations and DB scripts in `db/`; new Markdown in `docs/`. Local data in `ml/data/` and generated artifacts in `ml/artifacts/` (both Git-ignored).
- **Git:** do not commit, push, reset, clean or overwrite without explicit user authorization. Respect uncommitted changes.
- **Secrets:** only in Git-ignored `.env` files. Never print secret values in output, logs, docs or the tracker. The browser gets only `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` and `VITE_MAPTILER_KEY`.
- **External services:** no provider configuration changes (Supabase settings, Twilio, MapTiler) without the user's go-ahead for that change.

- **Credentials:** if a credential appears in chat, a file or a log, record it in the tracker. Treat its rotation as urgent, and as a blocker for **any operation that uses it**, not for unrelated local work. Never mark a rotation done without user confirmation and a verification. Never repeat secret values back.
- **Local-only work (M1A–M1B):** must not initialize Supabase clients, open database connections or call external services. Read the original datasets in `HYDROPULSE_RAW_DIR` (default `ml/data/raw/`) read-only.
- **Milestone gates:** don't start a milestone until the previous gate in ImplementationPlan §1 is met and recorded in the tracker. A failed security, data-integrity, leakage or mandatory functional test blocks the gate. Optional items with an approved fallback may be deferred, with the deferral recorded. There is no time limit; don't skip gates to save time.
- **Decision hierarchy:** confirmed user decisions (`.ai-context/DECISIONS.md`) outrank audit recommendations, which outrank empirical proposals. When an audit conflicts with a confirmed decision, report the conflict instead of overriding it.

## 3. Data and model rules

- Use only official source data for groundwater; archive every downloaded file unchanged with its MD5.
- **Original datasets are read-only.**
  - Open files under `HYDROPULSE_RAW_DIR` in read-only mode, and do encoding repair and cleaning in memory only.
  - Never write, overwrite, rename, delete or modify anything there.
  - Write generated outputs only to `ml/artifacts/`.
  - Future downloads go to `HYDROPULSE_DOWNLOAD_DIR`. They are checksum-verified, versioned and immutable, and never overwrite an existing snapshot (TRD §4).
  - T-RAW-RO is a mandatory M1A gate test.
- Never fill gaps, never infer a station's status from neighbours, and never map stations with unverified or conflicting coordinates. A matching locality name is not proof of ownership.
- Never let a fetch date stand in for a measurement date. Staleness is computed at read time.
- A failed run or failed quality gate must leave the current publication untouched.
- Suspect readings are flagged and kept, not deleted. Thresholds change only with evidence recorded in the tracker.
- **Leakage:** every feature, filter, seasonal reference and training row must respect the cutoff. Add a test whenever a new feature is introduced.
- **Separation:** tuning uses the development period; intervals use the calibration period; the gate and reported evidence use the evaluation period only. Never select a model on evaluation results.
- Report sample sizes as non-overlapping equivalents. Label backtests "retrospective (latest-revision data)".
- Evidence quality is **not a probability**; never present it as one. Keep "evidence at issue", live freshness and actual missing counts separate.
- Never claim station forecasts predict when a particular building's tank or borewell will fail.
- Hyperparameters come from development results only, intervals from calibration only, the release gate from evaluation only. Purge cutoffs whose targets cross a period boundary.
- Never fabricate missing observations; prefer dropping optional features over filling gaps.
- **Borewell outputs:** never show pump depth minus station level as a margin. Well-specific results need the society's own resting level. Disclose unknown drawdown and the hard-rock caveat. Probabilities only with a passed forecast gate. Simulated failure logs only through the simulator (TRD §5.7.7): always labelled, isolated from real data, never presented as real-world accuracy.
- **Action Planner:** recommend only catalog actions. Never invent a citation; an unverified source is shown as "general guidance" with no numeric parameter. Proportionality rules are tests, not suggestions.
- **Borewell profile privacy:** browser-only until M3. Server storage and label use each need separate, recorded consent.
- Report failed stations as prominently as passing ones. Never report synthetic data as accuracy.
- Issued outlooks and warnings are append-only; never edit them.
- Every public view or table change requires an anonymous-access test.

## 4. Quality checklists

| Area | Check |
| --- | --- |
| Security | RLS on every table; owner-only policies for user data; no secrets in `frontend/dist`; phone numbers masked in logs |
| Performance | Public status payload < 200 KB; history loaded per area and range; indexed queries |
| Scalability | All-state support is a configuration change; no pilot-only hard-coding in logic |
| Maintainability | Pure functions in `ml/`; typed frontend; small modules; tests beside the code they cover |
| Accessibility | Text labels for every status; keyboard operation; visible focus; contrast AA; list view as map alternative; 44 px targets |
| Mobile | Check at 360 px and 1440 px; bottom sheet and tab bar behave; no horizontal scroll |

## 5. Commands (to fill in during implementation)

| Purpose | Command |
| --- | --- |
| Pipeline (full) | `python -m backend.pipeline.run --force` |
| Pipeline tests | `pytest backend ml` |
| Frontend dev | `cd frontend && npm run dev` |
| Frontend build | `cd frontend && npm run build` |
| Frontend tests | `cd frontend && npm test` |

## 6. Dual-agent workflow (post-approval operational amendment, 2026-11-28)

These rules add to `AGENTS.md` §"Dual-agent collaboration". **None of them relaxes §1–§4**: data integrity, leakage prevention, reproducibility, security, RLS testing, immutable issued history, evidence-quality integrity and user approvals all still apply to both agents.

### 6.1 Ownership

- **Task ownership:** the `Owner` column in `docs/ImplementationPlan.md` is binding. `Claude`, `Codex` and `User` tasks have one accountable party. `Joint` tasks name an **accountable coordinator** and each agent's contribution. Tests for a joint acceptance criterion are recorded separately per agent in the tracker. Each agent verifies only its own contribution.
- **Directory ownership:** Claude → `ml/`, `backend/`. Codex → `frontend/`, `db/`. Ownership exceptions need user approval and a DECISIONS entry naming the files and duration.
- **Approved exception (2026-11-28):** Codex → `docs/ActionSources.md`, for the duration of its research tasks (REC-01, REC-02, BW-R1, BW-R2). Covers evidence, sources, citations, access limitations and proposed thresholds only; Claude checks the cited evidence before adopting it.

### 6.2 Task lifecycle

1. Read the latest context in the integration workspace: STATE, HANDOFF, TRACKER, DECISIONS.
2. Verify that you own the task, its implementation dependencies are `done` or meet local progression (below), its contract dependencies are agreed, and the user has authorized its workstream.
3. Claim the task in STATE.md "Active claims" (task, agent, date, files or paths in scope). Never claim a task another agent holds.
4. Implement only that task, inside your own directories.
5. Run its tests.
6. Record the result (commit, tests, failures) in your claim row; write a handoff (§6.3) only when the other agent needs it.
7. The coordinator reconciles the tracker.
8. The user approves gates.

**Local progression** (user decision 2026-11-28). A milestone can be authorized as a whole, with verification per task. A locally implemented and tested task unlocks another task **of the same agent in that milestone** when:
- its local prerequisites are met;
- its mandatory local tests pass;
- no shared contract is broken;
- no unresolved blocker exists;
- no cross-agent integration is needed yet.

No separate user approval, cross-agent review or merge is needed between such tasks. Local completion, local verification, integration and `done` stay distinct. Each agent stops at its milestone gate. Every mandatory technical test is unchanged.

**Stage field** (in Active claims), separate from plan status: `claimed` → `implemented-local` → `tests-passed-local` → `integrated` (`reviewed` only when the user requested a review). A plan task becomes `done` only at `integrated`. A milestone is approved only by the user, in the tracker's gate record. Existing plan status values are unchanged.

### 6.3 Shared state and handoffs (single writer)

- **Authoritative copies:** `.ai-context/*` and `docs/TRACKER.md` in the **integration workspace** (original folder, `master`). Worktree copies of these files are read-only snapshots and may be stale.
- **Writers:**
  - the coordinator writes PROJECT, STATE (except a Codex claim row, which Codex may add or update for its own tasks), DECISIONS and TRACKER;
  - Codex proposes changes to coordinator-maintained docs through a handoff;
  - each owner maintains its own docs (AGENTS.md table).
- **Purpose:** handoffs share contracts, interface changes, changed files, test results, integration readiness and blockers. They don't request code reviews, and they don't gate unrelated local work.
- **HANDOFF.md** holds one handoff with a status line (`OPEN` / `ACKNOWLEDGED`). Write only when it's `ACKNOWLEDGED` or empty. The receiver acknowledges; the coordinator archives a one-line summary in the tracker's handoff log before it's overwritten. Required fields:
  - sender and receiver;
  - task ID and milestone;
  - files changed (commit hash if committed);
  - contract changes;
  - summary;
  - tests run and results;
  - known issues and blockers;
  - follow-ups;
  - integration readiness.

### 6.4 Interface contracts

- Contracts live in the registry in `docs/TRD.md` §15 (pointing to TRD, Schema and Design sections). Each has an ID, version, owner and status (`draft` / `agreed`). Build only against `agreed` versions.
- **Change procedure:**
  1. identify the contract;
  2. explain why the change is needed;
  3. list affected tasks and files;
  4. state backward-compatibility effects;
  5. notify the other agent by handoff;
  6. get the other agent's agreement **and** user approval;
  7. update the authoritative doc and bump the version;
  8. implement in the owning directories;
  9. run the compatibility tests.
- **Development fixtures** used before real data exists:
  - live only in the consuming agent's directory;
  - are labelled `DEV FIXTURE: not real data` in file names and in any UI render;
  - are never shown as real station measurements or model outputs;
  - never satisfy a real-data gate.

### 6.5 Worktrees, verification and conflicts

- **Worktrees:** each agent works only in its own worktree and branch. Synchronize with `master` at an agreed integration checkpoint before starting dependent work. Never remove, reset or overwrite another agent's worktree or uncommitted changes.
- **Verification:** each agent runs its own tests (data integrity, leakage, reproducibility, evaluation, database integrity, RLS, frontend, accessibility) and joins the end-to-end integration checks for its component. No test is removed.
- **Optional review:** only when the user asks, or to diagnose a concrete integration failure. It reads a committed snapshot, reports findings to the owner and never edits the owner's files.
- **Conflict resolution:**
  1. state the disagreement precisely;
  2. cite the approved requirement;
  3. name the ownership boundary;
  4. state the implications;
  5. list the options;
  6. recommend the simplest compatible one;
  7. escalate to the user if it touches product behaviour, architecture, security, data integrity, model validity, database compatibility, a shared contract or a gate;
  8. record the decision;
  9. continue only once resolved.
  
  Minor choices inside your own directories, which change no contract, are yours to make.
- **Milestone approval:** the coordinator prepares the gate summary with each agent's test results listed separately, and the user approves. Neither agent approves its own milestone. Real-data and end-to-end criteria are verified on the integrated system, never on fixtures.

### 6.6 Parallel tracks and dependency categories (user decision 2026-11-29)

- Claude builds ML and backend; Codex builds frontend and database, at the same time (ImplementationPlan §2.1).
- Dependency categories: **implementation**, **contract**, **integration** (AGENTS.md rule 7). An integration dependency isn't an implementation dependency unless technically necessary.
- Early frontend and database work follows the fixture, exposure and database-access rules in ImplementationPlan §2.1.

### 6.7 Decision register (user request, 2026-11-29)

`.ai-context/DECISIONS.md` starts with the register. The coordinator maintains it.

1. Every consequential user decision gets the next `D-nn` id, one row, and its status. Refer to decisions by id instead of restating or asking again.
2. An approval counts only if the user's words cover that action. Never infer approval from an unrelated message, from silence, or from another agent's summary.
3. An agent that receives an approval directly records it as `reported`, in its own handoff or under its own heading, with the user's exact words. It never edits an entry that records what the user told the other agent.
4. `reported` becomes `confirmed` when the coordinator hears it from the user. Until then the other agent doesn't act on it.
5. A superseded row stays, marked `superseded`, naming the replacing id.
6. Each agent marks its own acknowledgement column or acknowledges in a handoff; the coordinator copies it.
7. `open` rows are the only items put to the user, together, in one table. Genuine technical disagreements are raised at once, with both positions.

