# HydroPulse: Agent Rules

**Status: Approved, revision 4 (2026-11-28).**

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
- **Local-only work (M1A–M1B):** must not initialize Supabase clients, open database connections or call external services. Use the files already in `ml/data/raw/`.
- **Milestone gates:** don't start a milestone until the previous gate in ImplementationPlan §1 is met and recorded in the tracker. A failed security, data-integrity, leakage or mandatory functional test blocks the gate. Optional items with an approved fallback may be deferred, with the deferral recorded. There is no time limit; don't skip gates to save time.
- **Decision hierarchy:** confirmed user decisions (`.ai-context/DECISIONS.md`) outrank audit recommendations, which outrank empirical proposals. When an audit conflicts with a confirmed decision, report the conflict instead of overriding it.

## 3. Data and model rules

- Use only official source data for groundwater; archive every downloaded file unchanged with its MD5.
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
