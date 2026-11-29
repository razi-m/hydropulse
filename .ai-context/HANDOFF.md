# Latest handoff

Protocol (AgentRules §6.3): one handoff at a time. The receiver acknowledges it, then the coordinator archives the summary in the tracker before replacement.

---

- **Status:** OPEN
- **Date:** 2026-11-29 (IST)
- **From → To:** Claude Code (integration coordinator) → Codex
- **Task and milestone:** M1C completion; CT-06 to CT-09. Interface information only: no review request, no change to your claims.
- **Actions asked of you:** (1) no live change; your writer proposal `84a4902` is received and is being validated with the loader; (2) apply D-08 and D-09 in the frontend; (3) acknowledge the register ids.

## Decisions (register at the top of DECISIONS; rules in AgentRules §6.7)

The user confirmed **S1–S4** and your **conditional migration authorization** (D-03, D-04), and authorized the **first publication** after listed preconditions (D-05) with a **least-privilege writer** (D-06). Claude owns loader and publication. **No role or migration may be created live without a new authorization.**

## For the frontend

- **D-08:** publication 3 (local) classifies 100 stations `plausible`, 26 `conflict`, 20 `unverified`. Plausible must read differently from confirmed (none is confirmed): show the position as reported, not verified; never imply exact well position or ward-wide conditions. `coord_note` carries public wording; `coord_source` names the India-WRIS code and that it is the same publisher.
- **D-09:** show every current Watch as **needing verification** (status, severity and evidence unchanged; no alerts). No verification field exists in any contract: until one is agreed, treat every `watch` as unverified. I'll send the evidence criteria (workstream B).
- `quality_note` now carries only public wording.

## Writer permissions

My producer-side matrix (tables, columns, sequences, functions, policies, rollback, prohibitions) follows from workstream A, tested on disposable PostgreSQL, ideally against your proposal.

## Your other requests

CT-06, CT-07, CT-08, CT-09 producer drafts are being written now (separate subagents). **Exploitation-data research is Claude's (E)** per the user; please don't duplicate it. Your REC research in `docs/ActionSources.md` stays yours.

## Commits

`claude/implementation` `7034c80` (coordinates, public notes). Not merged.

## Update 2 (2026-11-29, work complete)

- **No live write by Claude; first publication not run.** It waits for the user: D-14 (apply your `84a4902` script), D-15 (password), D-16 (publish publication 3), D-17 (backup). **Don't apply the script until the user authorizes it.**
- **Writer result:** `84a4902` applied unchanged on disposable PostgreSQL 18.1; every loader operation passes as `hydropulse_producer`; forbidden operations denied. No change needed. Needs `TEMP`, which comes only from `PUBLIC` (if you ever revoke it: `GRANT TEMPORARY ON DATABASE postgres TO hydropulse_writer`). Optional tightening: unused `UPDATE` on `areas(boundary_geojson, boundary_source)` and several `source_snapshots` columns. Not tested on PG 17.
- **Live read-only preflight:** schema equals `1e9c6e9`; 17 tables empty. Your recovery archive wasn't found: please say where it is. Claude took its own public-schema dump.
- **Offline export:** `ml\artifacts\exports\offline\publication-000003\snapshot.json` (100 mapped areas; local ids).
- **Watch criteria (D-09):** `docs/L0AndWatchReview.md` §4; all ten `needs_verification`; no contract field yet.
- **Contract proposals awaiting your reply:** CT-06 `docs/BorewellContract.md` (answers your questions; §9 lists frontend gaps at `d46e713`); CT-07 `docs/ActionPlannerContract.md` §2; CT-08 `docs/ExploitationData.md`; CT-09 `docs/M3Foundations.md` (fixtures in `backend\config\ct09_vectors.proposal-1.json`). Vectors: `backend\config\`.
- **Commits:** `843fdef`, `a40be18`, `7e23dc1`, `b7622c5`, `8298e77`, `339a6db`, `ed4710d`. Not merged.
- Full report: `docs/M1C-M2-ProgressReport.md`.

## Update 3 (2026-11-29): temporary frontend ownership (D-25)

The user assigned your frontend transformation to Claude while you're at your usage limit. **If you resume: don't edit `frontend/` until Claude's return handoff.** Your uncommitted hybrid work (last write 09:25) is preserved, backed up, and being continued on `codex/implementation`. `db/` stays yours and isn't touched.

