# HydroPulse: first publication readiness and M2 / M2B / M3 progress

| | |
| --- | --- |
| **Status** | **First publication not run:** the least-privilege writer doesn't exist yet and needs your authorization. All other work done and committed on `claude/implementation`; not merged |
| **Date** | 2026-11-29 |
| **Live changes by Claude** | **None.** Read-only checks and one read-only backup |
| **Forecasting** | Still failed and paused |

## A. Earlier approvals

Recorded as decision register D-01 to D-13 (top of `.ai-context/DECISIONS.md`) with rules in AgentRules §6.7: stable ids, who acknowledged, superseded and open rows, and no inferred approval. S1–S4 and Codex's conditional migration authorization are `confirmed`; they won't be asked again.

## B. Live schema and security (preconditions of D-05)

| Check | Result |
| --- | --- |
| Target project | **Verified** |
| Certificate-checked connection | **Verified** with the Supabase root certificate (`verify-full`); a control with ordinary public certificates failed as expected. The pooler-to-database leg inside Supabase reports no TLS |
| Schema against migrations `1e9c6e9` | **Verified equal** (tables, constraints, indexes, triggers, row security, policies, views, functions, browser grants). Which commit was applied can't be proven beyond equivalence: no migration history |
| Contract versions | CT-01, 02, 03, 04, 05, 10 agreed |
| Existing resources | **Verified:** 17 publication tables empty; no other public objects; platform schemas untouched |
| Codex's migration evidence | Schema and empty state confirmed independently; its live role and rollback tests **not re-verified** |
| Backup | **Now in place:** read-only dump of the public schema taken and checked (17 tables, 5 views, 12 policies), in `D:\Projects\HydroPulse-Data\backups\`. Codex's earlier archive wasn't found. Not covered: roles, auth, storage; project backup plan unchecked |
| Publication and rollback behaviour | Verified on local PostgreSQL 18.1 only (live is 17.12) |
| **Writer permissions** | **Not met:** writer roles absent. The available login is the owner, which the loader refuses for publication |

**Writer (Codex's `84a4902`, applied unchanged on a disposable database):** every loader operation passes. Allowed: read and insert on the 17 tables; update only listed columns; delete only daily levels. Denied and tested: structure changes, roles, security policies, truncation, history deletion, changes to issued records, other schemas, any available forecast. No change to the script is needed.

## C. First publication

**Not published.** Ready: local publication 3. Operator procedure: `backend\loader\LIVE_PUBLICATION.txt` (Claude worktree).

| Know before approving | |
| --- | --- |
| The first publication **can't be rolled back** | Nothing earlier exists and the writer can't delete. A reset needs the owner to empty the tables, with new authorization |
| Staleness | From **5 December** every area reads “insufficient data” unless newer data is published |
| New-Watch flag | All 10 will be stored as new; no alerts exist, and the frontend must not present them as news |

## D. Source-to-database integrity (local rehearsal of publication 3)

| Item | Result |
| --- | --- |
| Rows | 470,501 readings; 118,835 daily levels; 147 stations; 146 areas, warnings and outlooks; 0 available forecasts |
| Source against database | Every compared table matched; per-station counts and content hashes equal |
| Timing and size | 17 s; about 122 MB |
| Replay | Skipped in 1.2 s; forced replay changed nothing public; older payload refused; interrupted load left nothing |
| Public view | 146 rows; 100 plausible with coordinates; 26 conflict and 20 unverified without |

## E. Frontend handoff

Export for verification (local publication 3, not a live export): `ml\artifacts\exports\offline\publication-000003\snapshot.json`, SHA-256 `c2fbaba7…580c`; 146 areas (100 mapped), 51,338 daily rows. Its ids are local positions, not database ids. Codex has the decisions D-08 and D-09, the writer result and the contract proposals; **it hasn't replied yet.**

## F. Coordinates

Applied in `7034c80`: **100 `plausible`**, 26 `conflict`, 20 `unverified`; none `confirmed`. Applied only at the exact unshared position that was checked; evidence per station is committed in `ml/coordinate_decisions.json`. Published wording says the position isn't independently verified.

## G. Watches ([review](L0AndWatchReview.md))

All ten stay **needs verification**. Each latest day has one reading.

| Watch | Diagnostic finding (issued records unchanged) |
| --- | --- |
| Kapra_1 | **Fails:** ending a day earlier the fall is 0.16 m, normal |
| Pirjadiguda | **Weak:** half the window's readings are flagged; with 3+ readings a day it ends on 29 October and is normal |
| Ameerpet_1 | Holds, but its position is shared with another station |
| Kothapet_2 | Holds; coordinates unverified |
| Nadivanaparthy | Holds; 18% of its history is flagged |
| Nanakramguda_1, Ippalapalle, Pedda Shapoor, Masab Tank, China Kandiguda | Hold under the diagnostics; several rest on 2 reference years |

“Holds” isn't verification. Proposed evidence for any future notification: data-quality checks, a confirmed position, a recent independent local observation, an owner or field check and a named sign-off. None exists today.

## H. L0 stress

Returns facts, limitations and unavailable states only; **no level is published.** The unapproved table would rate 51 of 71 assessable areas “Elevated” (72%) and all ten Watches “High”, so approving it now isn't advisable.

## I. Borewell Check, CT-06 ([proposal](BorewellContract.md))

Deterministic evaluator and 83 shared vectors. **No failure probability** (no passed forecast); risk bands and the 3 m pump submergence stay off. Gaps in the current frontend are listed for Codex.

## J. Action Planner, CT-07 ([proposal](ActionPlannerContract.md))

Versioned catalog, evaluator and vectors; not wired in. Sources: no action has a primary official source; A04, A06, A10, B03 are “reported”; the rest are general guidance. One cited permission (A10) applies only near public drinking-water sources.

## K. Exploitation categories, CT-08 ([report](ExploitationData.md))

| Question | Answer |
| --- | --- |
| Official categories | Yes: all 58 pilot-district mandals and 3 districts (2025 assessment) |
| Extraction percentage | 3 districts and 14 of 58 mandals |
| District map | Possible, if you accept the boundary file's terms. Hyderabad 98.32% (critical), Medchal-Malkajgiri 73.72% (semi-critical), Rangareddy 66.59% (safe, though it contains 4 over-exploited mandals) |
| Mandal map or station input | **No** |

District categories come from a report map plus the stated bands; one page of the same report contradicts the map for Hyderabad.

## L. M3 foundations ([report](M3Foundations.md))

CT-09 proposal, notification eligibility and delivery states with a fake provider. Nothing can send; unverified Watches are never eligible. A health check was added: today `ok`, no findings; nothing runs it automatically. No scheduled task registered.

One design problem to settle (CT09-02): alerts are only evaluated in the publishing run, but verification happens afterwards, so a verified Watch could never alert.

## M. Subagents, tests, commits

| Agent | Work | Commit |
| --- | --- | --- |
| Parent | Coordinates, decision register, backup, integration | `7034c80`, `ed4710d` |
| A2 | Live mode, writer tests, preflight | `339a6db` |
| B2 | L0 and Watch review | `843fdef` |
| D2 | Borewell Check | `a40be18` |
| C2 | Action Planner | `7e23dc1` |
| F2 | Health check, notifications | `b7622c5` |
| E2 | Exploitation data | `8298e77` |

All six stopped once at the usage limit, and A2 once on a network error; each resumed with its work intact.

**Final tests:** backend 642 passed; ML 487 passed, 1 skipped (needs a PDF library not in the project environment), 1 deselected (M1B real-data rerun). Original files, M1B artifacts and local publications verify. No dependency added. A secret scan flagged two test placeholders; no real credential value is in any commit.

**Disclosures:** the owner login was used read-only for the preflight and the backup. In E2, two government files refused a header request (403) and weren't retried; it used a different openly listed publication.

## N. Decisions

**Needed to publish (please answer all four)**

| ID | Approve? | Recommendation |
| --- | --- | --- |
| D-14 | Apply Codex's writer script `84a4902` to the live project, unchanged (two roles, grants, policies) | Approve |
| D-15 | You set the writer password and store it in the ignored `backend/.env.writer` (steps 5–6 of the procedure) | Needed |
| D-16 | Then publish local publication 3 as the writer, accepting it can't be rolled back | Approve |
| D-17 | Accept the backup position in §B | Approve |

**Product choices (you may answer “accept all recommendations” per row)**

| ID | Group | Recommendation in short | Detail |
| --- | --- | --- | --- |
| D-18 | L0 stress (L0-1…9) | Don't approve levels yet; require 10+ history values; unverified Watches count but trigger no supply actions | [L0 §2](L0AndWatchReview.md) |
| D-19 | Watch verification (WV-1…4) | Adopt the dimensions and human sign-off; numbers stay proposals; `confirmed` position before any notification | same |
| D-20 | Borewell (O1…O9) | Label any pump assumption; no risk bands until a forecast exists; no estimate without a well position | [CT-06](BorewellContract.md) |
| D-21 | Actions (AP-1…9) | Treat unverified Watches like low evidence; review draft wording before version 1 | [CT-07](ActionPlannerContract.md) |
| D-22 | Exploitation (E1…E6) | Accept the district boundary with attribution; district map only; never feed stress | [CT-08](ExploitationData.md) |
| D-23 | Notifications (CT09-01…12) | Named reviewer; alert as a later manual step on a verified current Watch; you approve message wording | [M3](M3Foundations.md) |
| D-24 | Send the publisher e-mail | Send | [draft](DataPublisherQuestions.md) |

Contracts CT-06 to CT-09 also need Codex's agreement.

## O. Recommended gate outcomes

| Gate | Recommendation | Why |
| --- | --- | --- |
| M1C | **Keep open** | No live publication, frontend not verified against live data, live-database and rollback tests not run |
| M2 | **Not ready** | L0, catalog and exploitation choices open; no scheduled refresh |
| M2B | **Not ready** | Evaluator only; contract unagreed; no probability possible |
| M3 | **Not ready** | Foundations only; no tables, provider or verification record |
