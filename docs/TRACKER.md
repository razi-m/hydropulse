# HydroPulse: Project Tracker

Update this file after every project change, including revisions to planning docs ([AgentRules](AgentRules.md) rule 3).

## Status

| | |
| --- | --- |
| **Project status** | Parallel development. Live schema deployed (empty). **First publication waits for writer authorization (D-14…D-17).** M2, M2B, M3 foundations local, not merged. Forecasting paused, M1B gate failed |
| **Current phase / milestone** | M1C: publication readiness; M2 / M2B / M3 preparation |
| **Active task** | Claude: none; waiting for D-14…D-24. Codex: see STATE claims |
| **Agents** | Claude Code: ML, data, backend, integration coordinator · Codex: frontend, database ([AGENTS.md](../AGENTS.md)) |
| **Approval** | Rev 1 → first audit. Rev 2 → second audit. Rev 3 → R01–R07. **Rev 4 approved by the user 2026-11-28**, including D1–D8. Post-approval amendments 4.1 below. |
| **Time limit** | None (decided 2026-11-28); go/no-go gates per milestone |
| **Last updated** | 2026-11-29 |

## Completed

| Date | Task | Notes |
| --- | --- | --- |
| 2026-11-29 | **Live read-only preflight and backup** | Schema equals `1e9c6e9`; 17 tables empty; public-schema dump verified; writer roles absent. No live write |
| 2026-11-29 | **Workstreams A2–F2** (`7034c80`…`ed4710d`; not merged) | [M1C-M2-ProgressReport](M1C-M2-ProgressReport.md); backend 642, ML 487 tests pass |
| 2026-11-29 | **Parallel workstreams A–F** (`0ff801c`…`1320774`; not merged) | [IntegrationProgressReport](IntegrationProgressReport.md): loader, offline export, quality screening, coordinate research, operations, M2 preparation; 246 backend and rule tests, 316 ML tests |
| 2026-11-29 | **Codex report: live schema deployment** `1e9c6e9` and `2cabd93` | Reported: 0001–0004 applied to the live project and verified; no production data. Cites user approval. **Not verified by the coordinator; user confirmation requested** |
| 2026-11-29 | **CT-02, CT-04 agreed v1** | Both agents |
| 2026-11-29 | **MB-01…06 local measured-only pipeline** (`fc65713`, `11ad17d`; not merged) | [MB-ProgressReport](MB-ProgressReport.md): 146 areas, 10 Watch / 61 no unusual / 75 insufficient; all outlooks unavailable; 66 backend and 256 ML tests pass; no database |
| 2026-11-29 | **M1B-R2 seasonal residual experiment** (`683a4b4`) | Failed the pre-registered rule: pooled error 1.055 of the seasonal median (1.026–1.082). Model experiments stopped; 2026 test closed |
| 2026-11-29 | **R-1…R-9 decided; commits authorized** | `5e63186` backend preparation, `1336fc9` M1B-R research, `3066f18` documents. Rainfall forecast archives researched; publisher e-mail final, not sent |
| 2026-11-29 | **CT-03 agreed v1; CT-10, CT-01, CT-05 v1 agreed by both agents; Codex reports** `6addb16`, `6f42cab`, `2593a00`, `b89a828`, `5b03949` | Recorded as reported; not integrated |
| 2026-11-28 | Audit of `HydroPulse-Claude-Context.md` vs `research.md` | Conflicts resolved with the user; `.ai-context/DECISIONS.md` |
| 2026-11-28 | `git init` (user-authorized) | No commits made |
| 2026-11-28 | Reference images saved | `docs/reference/` |
| 2026-11-28 | Local secrets stored and Git-ignored | `backend/.env`, `frontend/.env.local`; `.gitignore` updated; `git check-ignore` verified |
| 2026-11-28 | P0-02 NWDP access and 2026 profile | Public CKAN API, licence "Other (Open)", MD5 in metadata; 755,015 rows; latest 2026-11-27 18:00; MD5 `6e2e70cf…` verified |
| 2026-11-28 | Supabase checks | REST and publishable key work; phone auth enabled (provider plain `twilio`, to switch to Verify) |
| 2026-11-28 | S-01 pooler connection | Session pooler (`aws-1-ap-southeast-1`) saved to `backend/.env`; TCP 5432 reachable over IPv4. Login not yet tested. |
| 2026-11-28 | P0-03/P0-04 Phase 0 drafts and cross-review | All eight docs |
| 2026-11-28 | P0-05 2021–2025 audit | MD5 `ca275a72…` verified; key continuity confirmed; urban telemetry mostly from 2024. Throwaway scripts; reproduced as artifacts in M1A-04. |
| 2026-11-28 | P0-06 pilot proposal | Bachupally provisional M1 station; 7 candidates + 2 pending coordinate verification (PRD §4.1) |
| 2026-11-28 | P0-08 audit corrections (revision 2) | External audit findings C01–C07 and ML, schema, flow, design and plan findings applied; see "Audit resolution" |
| 2026-11-28 | P0-10 second-audit corrections (revision 3) | R01–R07 and refinements applied; see "Second audit resolution" |
| 2026-11-28 | Revision 4: borewell engine + Action Planner | Specified: TRD §5.7–5.8; PRD G7–G8, US11–14, F12–F17, FR19–26; Schema §3.17–3.19; UserFlows §5a–5b; Design components; ImplementationPlan M2-10..12, M2B, research track, M3-06/07, M4-05/05b; AgentRules |
| 2026-11-28 | **P0-07 Phase 0 approval** | User approved revision 4 |
| 2026-11-28 | **G-01 baseline commit** | `cc3e9bd` on `master`: 1,667 files (docs, context, tooling). `.env` files, datasets and the graph cache are excluded by `.gitignore`; a secret scan found nothing. |
| 2026-11-29 | **M1B-R data foundation, development study and backend preparation** (not committed) | [M1BR-ProgressReport.md](M1BR-ProgressReport.md). Rainfall: NWDP Telangana and CWC telemetry unusable; IMD district holds 100 days; **IMD 0.25° grids 2021–2025 used**. Development (≤ 2024, 333-station pool): past rain adds no meaningful skill (0.993, 0.984–1.000); oracle rain would (0.914); best model ties the seasonal median; no locked test opened. Release criteria proposed. `backend/pipeline` 34 tests; ML 253 passed, 1 deselected (would append to the preserved M1B log); M1B artifacts, backup, originals and 11 snapshots verified. Disclosed: one speed-only code change and rerun after the first summary (identical outputs); comparisons added after results |
| 2026-11-29 | **M1B-R investigation report** (documentation only) | [M1BR-InvestigationReport.md](M1BR-InvestigationReport.md): causes, stations, rainfall sources, design, priorities; no model trained; descriptive screening on data to 2025-12-31 (2026: day counts only). Finding: no station reaches 30 calibration errors in April–December 2025. [M1C-PreparationRequirements.md](M1C-PreparationRequirements.md) prepared (G6). Not committed |
| 2026-11-29 | **M1B gate decisions G1–G7** | Accepted with failed release gate; no forecast published; M1B preserved unchanged; Codex frontend is the baseline (Leaflet + OSM); no database access before rotation; G5 contract approval pending |
| 2026-11-29 | **M1B-01…07, T-ML: implemented and evaluated** (`76328d6`; not integrated) | [M1B-EvaluationReport.md](M1B-EvaluationReport.md). Release gate **failed**: ratio 0.984 vs ≤ 0.95, MAE 0.488 m vs 0.496 m, 22 non-overlapping windows. Interval unavailable (28 calibration errors). Forecast warnings unavailable 45/45. 237 tests pass; repeat run byte-identical; raw files unchanged. Model `mv_23359171571e9576a6eb2b20` (stored, serves no forecast). Config `04fc7a84a4e67595` committed before evaluation and unchanged. **Post-run fix:** the warning `label` was overwritten; fixed in `76328d6` and rerun; only label fields, code version and model ID differ; metrics identical |
| 2026-11-29 | **Codex report: frontend adoption** `1dac2e3` (recorded as reported; not integrated) | Teammate React/Vite/TS web app adopted into `frontend/`. Reported passing: locked install, dev, build, preview, desktop and phone smoke. Reported gaps: no web-app tests, 385 px layout at 360 px, duplicate section ID, no favicon, illustrative ward figures and sample wells, in-page navigation only, no History or Report Card, Leaflet/OSM instead of the approved map stack. FE-01…07 acceptance criteria are not met by the adoption; task definitions unchanged until the user decides |
| 2026-11-29 | **M1A gate approved; integrated** | User approved D1–D8 with conditions. Station notes `a4f8563`; Python 3.11.9 venv with pinned XGBoost 3.2.0, pandas 3.1.1, NumPy 2.4.6, scikit-learn 1.9.1, matplotlib 3.11.2, pytest 9.2.0 (one corrupted download rejected by pip's hash check, retried). Merged to `master` at `cd3d807`; 122 tests pass on the integrated tree under 3.11; 3.11 and 3.14 outputs identical apart from the new notes and plot rendering. M1B authorized |
| 2026-11-29 | Codex claim noted | STATE: "FE-01 through FE-07 (adoption)": the user replaced from-scratch frontend work with adopting and verifying a teammate frontend (`frontend_teammate/`, untracked). Task definitions in the plan are unchanged |
| 2026-11-29 | **Parallel development correction** (user-approved) | Routine cross-agent reviews removed (PA-08); FE-01…07, DB-01, DB-02 added and authorized (FE, DB-01); UI tasks split into impl/contract/integration (PA-09); CT-10 split from CT-01 (PA-10); database authoring separated from applying (PA-11); research secondary; pending M1A review cancelled (no findings had been delivered to the repository). Documentation only; tests, gates and security conditions unchanged |
| 2026-11-29 | **M1A-05 recommendations and gate review package** | [M1A-GateReview.md](M1A-GateReview.md): feasible with conditions; decisions D1–D8 await the user. 121 tests; 39 outputs byte-identical across two real runs; independent stdlib check matched flags and daily medians on 28 stations |
| 2026-11-29 | **M1A-04 audit** `b9845c3` | Bachupally and both fallbacks; threshold, duplicate and time-alignment evidence; plot |
| 2026-11-29 | **M1A-03 daily series; T-DATA** `87513e8` | 908,655 station-days; 1 station without a valid reading; 384 stale at 2026-11-27 |
| 2026-11-29 | **M1A-02 validation** `05fd552` | 343 hard-invalid; 2,394 duplicate rows removed; flags: 258,964 ground, 3,505 depth, 14,693 jump, 2,297 conflicting. Loader now detects short rows |
| 2026-11-28 | **M1A-01 verified and committed** `d302a22` | Re-ran 69 tests; independent stdlib script matched 3,743,521 rows, 929 station IDs, keys and per-station counts; both files strict UTF-8; 21 fields on every row. Locally verified; independent review pending |
| 2026-11-28 | **WF-05 reconciled, WF-06 approved, M1A authorized** | Codex verdict **FAIL** (one blocking finding: REC-01 required editing `ActionSources.md` without an ownership exception). Resolved by user exception; register in ImplementationPlan §2.7. Local progression added. Corrections not yet reviewed by Codex. TRD §3 UTF-8 statement corrected |
| 2026-11-28 | **M1A-01 implemented, tests passed locally** (not reviewed, not integrated) | `ml/hydropulse_ml/` (identity, loader, stations, config, local_run), `ml/tests/`. 69 tests pass, including T-LOCAL and T-RAW-RO checks for this stage. Real data: 3,743,521 rows read and identified, 0 rejected, 929 stations and 929 initial aliases; 689 in the 2026 file, all also in 2021–2025; Hyderabad + Ranga Reddy + Medchal: 147 keys, 134 in 2026 (matches the P0-05 audit). Raw MD5, size and mtime unchanged. Bachupally = `st_9635c3144c9d`. Outputs in `ml/artifacts/identity/` (Claude worktree) |
| 2026-11-28 | **PA-00 limited exception** (explicit user authorization) | Claude may begin **M1A-01 only**, with its directly associated local verification, while Codex completes WF-05. WF-05, WF-06 and the M1A gate stay open. No M1A-02, no network or Supabase, no `frontend/` or `db/` changes, no contract changes, no commits or merges. A blocking WF-05 finding that affects M1A-01 pauses the affected work. All other gates and ownership rules unchanged |
| 2026-11-28 | **Raw-dataset protection amendment** (user-approved) | M1A-01 requires read-only originals, in-memory repair and cleaning, no writes under `HYDROPULSE_RAW_DIR`, outputs to `ml/artifacts/`. New mandatory M1A gate test **T-RAW-RO** (Claude; review Codex). New task **M1C-00** to finalize `HYDROPULSE_DOWNLOAD_DIR` (proposed default `ml/data/downloads/`), required before M1C-02. TRD §4 (fetch, data directories, retention), §14, architecture diagram; AgentRules §2–3; DECISIONS. No permissions changed, no directories created, no code. Graph check: 120 tasks, 0 mismatches |
| 2026-11-28 | **WF-04 data path (credential-free)** | `D:\Projects\HydroPulse-Claude\ml\.env` holds one non-secret line, `HYDROPULSE_RAW_DIR=D:\Projects\Datanyx'26\ml\data\raw` (UTF-8, no BOM, so the key parses cleanly). Ignored by `**/.env`. Path resolves; both CSVs present, MD5s match (`ca275a72…`, `6e2e70cf…`), not modified, not copied (worktree `ml/data/` holds only `.gitkeep`). No Supabase, Twilio or MapTiler credentials in either worktree; Codex worktree has no `.env` at all. No dependencies installed, no code written |
| 2026-11-28 | **WF-03 worktrees** | `git worktree add` from `master` @ `cfe23da`: `D:\Projects\HydroPulse-Claude` [`claude/implementation`], `D:\Projects\HydroPulse-Codex` [`codex/implementation`]. All three workspaces clean at `cfe23da`; integration workspace stays on `master` |
| 2026-11-28 | **WF-02 documentation commit** | `cfe23da` on `master` (parent `cc3e9bd`): the 12 framework documentation files only, including the three G-01 bookkeeping edits. Pre-commit checks: HEAD was `cc3e9bd`, nothing pre-staged, no untracked files, secret scan 0 matches |
| 2026-11-28 | **WF-01 approved; PA-00…PA-07 applied** | User approval recorded (Plan §2, AgentRules §6, TRD §15, DECISIONS). Dependencies of M1A-01, the research track, CT-01/03, M1C-01…06, M1C-07b, T-PUB-B, T-R06-B, T-R07, M2-12, M2B-03 and SIM-01 updated; graphs converted; check: 0 mismatches. Credential-free setup recorded |
| 2026-11-28 | **WF-01 dual-agent workflow documentation** | AGENTS.md, CLAUDE.md, AgentRules §6, Plan ownership and §2, TRD §15, tracker, .ai-context. Verified: 118 tasks owned, 0 duplicate IDs, graph = tables (0 mismatches), no stale split IDs. Approved 2026-11-28; committed in `cfe23da` |
| 2026-11-28 | REC-01 / REC-02 research, pass 1 | [ActionSources.md](ActionSources.md). **Reported:** HMWSSB green-water tankers (from 1 Nov 2026), RWH mandate for larger premises (reported threshold over 300 sq yd, Jul 2025), MRO/WALTA borewell permission (250 m rule; new borewells only for essential drinking water, Oct 2026). **Unverified:** CGWB manual content, staggered-pumping guidance, IMD normal rainfall. Primary PDFs blocked here (TLS or fetch policy); a direct `curl` download was denied by the permission system and not attempted again. |

## Dual-agent workflow (post-approval operational amendment, **approved by the user 2026-11-28**)

Phase 0 product planning is not reopened. This amendment adds ownership and coordination only.

| Item | Record |
| --- | --- |
| Responsibility division | Claude: `ml/`, `backend/` (ML, data, backend). Codex: `frontend/`, `db/` (frontend, database). User: final authority |
| Integration coordinator | Claude Code (initial). Maintains this tracker, the plan, the PRD and `.ai-context` PROJECT/STATE/DECISIONS. No right to modify Codex-owned files |
| Shared-document ownership | Table in `AGENTS.md` rule 5 |
| Task ownership | `Owner` column on every task (120 tasks, incl. T-RAW-RO and M1C-00) in [ImplementationPlan](ImplementationPlan.md) §3. Split tasks: M1C-07a/b/v, T-PUB-B/D, T-R06-B/D, M2-06a/b, M2-11a/b, M3-04a/b, T-AUTH-2a/b |
| Contracts | Registry CT-01…CT-09 in [TRD](TRD.md) §15 (all `draft`); readiness tasks in ImplementationPlan §2.3 |
| Dependency amendments | PA-00…PA-07 **approved and applied** to task tables and graphs (ImplementationPlan §2.4); subject to mandatory gates, approved scope and independent Codex review |
| Context synchronization | Authoritative `.ai-context/*` and this tracker live in the integration workspace on `master`; single-writer rules; `HANDOFF.md` OPEN/ACKNOWLEDGED; "Active claims" stages in STATE.md (AgentRules §6.2–6.3) |
| Worktrees | `claude/implementation` → `D:\Projects\HydroPulse-Claude`; `codex/implementation` → `D:\Projects\HydroPulse-Codex` (ImplementationPlan §2.5). **Created 2026-11-28 from `cfe23da`**; synchronized with the reconciliation commit |
| Setup tasks | WF-01…WF-06 **done** (WF-05: FAIL verdict, reconciled; WF-06 approved 2026-11-28) |
| Security condition | Rotation remains a requirement before M1C database access (F-18). S-00 history: the same credentials would be placed in two worktrees. Recorded as an M1C gate condition |

### Gate records

| Milestone | Claude results | Codex results | Review | User approval |
| --- | --- | --- | --- | --- |
| M0 | Phase 0 docs | — | Two external audits | **Approved 2026-11-28** |
| M1A | 121 tests at review snapshot; 122 on the integrated tree | — | Removed (PA-08) | **Approved 2026-11-29** with conditions |
| M1B | 237 tests; release gate failed; [report](M1B-EvaluationReport.md) | — | None (PA-08) | **Accepted 2026-11-29 (G1)**; release gate failed; not merged |

### Handoff log

| Date | From → To | Task | Summary | Status |
| --- | --- | --- | --- | --- |
| 2026-11-28 | Claude → (none) | Phase 0 | Pre-framework status note (Phase 0 rev 4 approved; next M1A-01). Superseded by the framework handoff; archived here | Archived |
| 2026-11-28 | Claude → Codex | WF-05 prep (rev 1) | Read AGENTS.md, AgentRules §6, Plan §2, TRD §15; review ownership and PA-00…07 | Superseded by rev 2 before acknowledgement |
| 2026-11-28 | Claude → Codex | WF-05 independent framework review (rev 2) | Review framework, Codex responsibilities and the applied PA-00…PA-07; reply with blocking / should-fix / minor findings | Superseded by rev 3 before acknowledgement |
| 2026-11-28 | Claude → Codex | WF-05 independent framework review (rev 3) | Same scope; adds review snapshot `cfe23da`, workspace paths, and the rule to read and write context at the integration workspace | Superseded by rev 4 before acknowledgement |
| 2026-11-28 | Claude → Codex | WF-05 independent framework review (rev 4) | Adds the raw-dataset protection amendment (M1A-01, T-RAW-RO, M1C-00, TRD §4/§14, AgentRules) and the new review snapshot (the `master` commit after `e115e52` titled "Raw dataset protection: read-only originals, T-RAW-RO, download directory") | ACKNOWLEDGED; review returned: **FAIL** (1 blocking: REC-01 ownership). Resolved by user exception 2026-11-28; archived |
| 2026-11-28 | Claude → Codex | REC-01/02, BW-R1/R2; M1A review | Research plus review of M1A-01 `d302a22`; check the WF-05 corrections | ACKNOWLEDGED; research claimed. M1A review **cancelled by the user** 2026-11-29 before any findings were delivered; archived (full text in commit `bdb963f`) |
| 2026-11-29 | Claude → Codex | Parallel tracks: FE-01…07, DB-01 | New assignments; no implementation review; research secondary | ACKNOWLEDGED by Codex |
| 2026-11-29 | Codex → Claude | Teammate frontend adoption (FE-01…07) | `1dac2e3` on `codex/implementation`: adopted web app in `frontend/`; install, dev, build, preview and desktop/phone smoke reported passing; no web-app test suite; illustrative ward data; proposes reconciling FE task definitions and the map stack | ACKNOWLEDGED 2026-11-29; proposals await the user; not integrated (full text in commit `15e906a`) |
| 2026-11-29 | Claude → Codex | M1B outcome; CT-03/CT-05 proposals | Forecast unavailable for Bachupally; proposals in TRD §15.1 for agreement | ACKNOWLEDGED by Codex 2026-11-29 03:30; no contract reply yet; archived |
| 2026-11-29 | Claude → Codex | CT-03 approved; CT-05 state; data sources; availability | Asks for CT-03 consumer agreement and comments on CT-05 consumer parts | ACKNOWLEDGED by Codex; replies archived below |
| 2026-11-29 | Codex → Claude | CT replies | Agreed CT-03 v1; CT-05 consumer shape compatible; CT-10 draft and CT-01/02/04 points; recorded a Supabase authorization (see conflict) | Acknowledged reply; archived |
| 2026-11-29 | Codex → Claude | CT agreements | CT-10, CT-01, CT-05 v1 agreed; S1–S4 accepted; CT-02 projection and CT-04 typing to confirm; local migrations only | Acknowledged reply; archived |
| 2026-11-29 | Claude → Codex | Connect measured data | CT-02 columns, CT-04 typing, producer outputs, forecast and rainfall limits, Supabase conflict | ACKNOWLEDGED by Codex; replies archived below |
| 2026-11-29 | Codex → Claude | CT-02/04, S1–S4, live deployment | Agreed CT-02/04 v1; reported user approval of S1–S4 and live application of 0001–0004; M2 interface requests CT-06/07/08 | Acknowledged replies; archived |
| 2026-11-29 | Claude → Codex | Loader and export ready; confirm live actions | Producer results, findings on migrations, no first publication without the user's authorization | ACKNOWLEDGED by Codex; reply archived below |
| 2026-11-29 | Codex → Claude | Writer role, CT-06…09 | Writer proposal `84a4902` committed and tested; `d46e713`; asks for the writer matrix, CT-09 and CT-06/07/08 replies; quoted its approval evidence | Acknowledged; archived |
| 2026-11-29 | Claude → Codex | M1C completion; frontend D-08, D-09 | Decisions D-01…D-13; writer proposal request | OPEN |

**2026-11-29:** rows above that mention review of implementation are superseded by PA-08. Ownership by stage: ImplementationPlan §2.1.

## Post-approval amendments 4.1 (2026-11-28)

| Amendment | Source | Where |
| --- | --- | --- |
| Credential rotation (S-00) **waived** by the user; risk accepted; no longer gates M1C | User ("m1c isn't necessary"; agent interpretation, correctable) | TRD §10; ImplementationPlan §1, S-00, M1C-01; DECISIONS |
| **Borewell failure simulator** + L2 pipeline demo on simulated logs (SIM-01, SIM-02, T-SIM in M2B), with isolation and labelling guardrails; amends D5 | User request | TRD §5.7.5, §5.7.7, §14; Schema §3.9; PRD FR27; AgentRules |
| Source verification levels `primary` / `reported` / `unverified` | Agent, after REC-01 | TRD §5.8; PRD FR28; ActionSources.md |

## Audit resolution (external Phase 0 audit, 2026-11-28)

| Finding | Resolution | Where |
| --- | --- | --- |
| C01 exposed credentials | Rotation is now blocker S-00, required before migrations | TRD §10, ImplementationPlan S-00 |
| C02 stale warnings persist | Staleness computed at read time; `effective_status` in `v_current_status` | TRD §5.3.5, Schema §4, PRD FR8 |
| C03 circular intervals | Dev / calibration / evaluation split; interval from calibration only | TRD §5.2 |
| C04 incomplete Watch logic | Full decision table, independent triggers, minimum decline 0.10 m, ±2-day baseline, mid-rank percentile | TRD §5.3 |
| C05 views vs permissions | `public_refresh_status` table; column grants; anonymous-access tests | Schema §3.15, §4–5 |
| C06 rollback semantics | Measurements not versioned; issued records store their inputs; separate raw-import rollback | TRD §12.1 |
| C07 cleaning thresholds | Two tiers: hard-invalid rejected, suspect flagged and kept; thresholds reviewed in M1A | TRD §5.1, Schema §6 |
| Six-hour budget conflict | Removed (user confirmed) | PRD, ImplementationPlan, DECISIONS |
| Roadmap | M1A/M1B/M1C split; OTP, saved areas and WhatsApp moved to M3 | ImplementationPlan §1 |
| OTP provider | Twilio Verify on trial; Supabase test numbers fallback | DECISIONS, TRD §2 |
| Schedule | Monday 06:00 IST confirmed | DECISIONS, TRD §12 |
| Bachupally-only model first | Adopted; pooling evaluated in M2 on the dev period | TRD §5.2 |
| Overlapping targets, zero-persistence, implausible output, reproducibility, revised-data label | Specified | TRD §5.2 |
| Warning accuracy | Historical hits, misses, false alarms, lead time | TRD §5.3.6 |
| Evidence quality, not confidence | Renamed; missingness separate; two scores | TRD §5.4, Design §5, UserFlows §5 |
| Station identity / aliases | Single canonical algorithm; `station_aliases`; display vs source coordinates | Schema §3.1–3.2 |
| Arrays for snapshot refs | Junction tables | Schema §3.6 |
| Issued records lack exact inputs | Measurement timestamp, baseline, states stored | Schema §3.12–3.13 |
| Failed models invisible | Model versions always written; Report Card lists failures | Schema §3.9, Design §5 |
| View name mismatch | `v_issued_history` used everywhere | TRD §6, Schema §4 |
| Exploitation identity | Assessment year in the PK | Schema §3.14 |
| Exactly one current publication | Partial unique index + deferred trigger | Schema §3.11 |
| Abandoned runs | Lock first, then mark abandoned | TRD §4 |
| Unchanged hash / daily recompute / retention / batch gates | Specified | TRD §4, Schema §3.8 |
| WhatsApp duplicates and status visibility | pending/sent/failed/unknown state machine; `v_my_alert_status`; localhost link note | TRD §5.6, Schema §3.16, UserFlows §9 |
| Coordinate ownership | A matching name isn't proof; conflict stations pending independent confirmation; 2 pilot candidates set to pending | TRD §5.1, PRD §4.1 |
| Design gaps (attribution, polygons, day-14 endpoint, modal vs non-modal, freshness lines, Report Card failures, exploitation labels) | Specified | Design §2, §5, §6 |
| Plan gaps (split ML tasks, offline JSON task, test exit criteria, station search independent of MapTiler, OTP split, baseline commit, gates) | Specified | ImplementationPlan §1, §3 |

Not adopted as-is: none. The audit's statement that the time limit had already been removed was confirmed with the user before applying it.

## Second audit resolution (revision 3, 2026-11-28)

| ID | Correction | Files |
| --- | --- | --- |
| R01 | S-00 no longer gates Phase 0 approval or M1A/M1B; gates M1C-01 and any use of the exposed credentials. Local-only mode makes no Supabase or network connection (T-LOCAL). S-00 done only with user confirmation + M1C-01 verification. | ImplementationPlan §1, §3; TRD §4, §10; AgentRules §2 |
| R02 | Evidence = 100 × weighted sum; round half up; High ≥ 75, Medium 50–74, Low < 50; "78 · Medium" examples corrected to High; separate observed/forecast scores; deterministic ranking; evidence at issue vs live freshness vs missing count | TRD §5.4; UserFlows §5; Design §5 |
| R03 | `publication_models` and `model_version_snapshots` junctions; `model_versions.station_id` and `training_subset_fingerprint` in identity; `station_model_evaluations` with `training_unavailable`; Report Card lists all outcomes | Schema §2, §3.9–3.11, §4; TRD §4, §5.2 |
| R04 | Periods defined on cutoff + target with purging; training rows need target ≤ cutoff; dev-only tuning, calibration-only intervals, evaluation-only gate; boundary tests in T-ML | TRD §5.2, §14; ImplementationPlan M1B-03, T-ML |
| R05 | Column grants (no provider ID, error, attempts) + owner RLS; `security_invoker` view works with those grants; M3 acceptance (T-AUTH-2) | Schema §3.16, §5; TRD §9 |
| R06 | Four timestamps; read-time station/input staleness, outlook expiry, newer-readings note, rollback banner; no alerts on rollback; T-R06 regression | TRD §5.3.5, §5.6, §12.1; Schema §4; PRD FR8; UserFlows §5, §12; Design §5 |
| R07 | Processing fingerprint; snapshot `validation_status`; downloaded/validated/published states; reprocess on failed prior attempts and config changes; crash-after-commit recovery; non-blocking lock; T-R07 | TRD §4; Schema §3.4, §3.5, §3.11, §3.15, §7 |
| P1 ML | Single `min_training_rows` (proposal 150); drop optional long lags instead of substituting; same-duration observed reference; observed completeness 10/15; actual non-overlapping count; small-sample severity cap; warning-evaluation semantics; near-zero persistence not assumed faulty; daily median vs latest reading | TRD §5.2–5.3.6 |
| P1 DB | Raw-import rollback for bad-only readings; `v_public_snapshots`; non-blocking lock; no-valid-measurement stations; no automatic merging (relocation = new station); plausible vs confirmed coordinates; readings public for pilot only; storage to be measured | TRD §4, §5.1, §11, §12.1; Schema §3.1–3.4, §4, §5 |
| P1 UX | FR3 two-tier validation; three tabs in M1–M2; illustrative labels; no tank/borewell run-dry claims; no blanket reassurance with one trigger; test-number OTP vs real SMS | PRD §2, FR3, FR6, FR8, FR17, FR18a; UserFlows; Design |
| P2 Plan | M2-03 depends on M2-02; station search (M2-04a) independent of MapTiler (M2-04b optional); mandatory vs optional gate criteria; failing mandatory tests block; P0-09 judging criteria task; acceptance-test map R01–R07 (§5a); deferred empirical decisions register (§5b) | ImplementationPlan |

Conflicts with confirmed decisions: none found. All corrections are consistent with `.ai-context/DECISIONS.md`.

## Pending (next)

1. **User:** D-14…D-17 to publish; D-18…D-24 product choices ([report §N](M1C-M2-ProgressReport.md#n-decisions)).
2. **Claude:** after authorization, guide the writer setup, publish publication 3, verify, export.
3. **Codex:** replies on CT-06…09; apply D-08, D-09; verify the frontend after publication.

### Workspace layout

| Workspace | Path | Branch | Purpose | Untracked local files |
| --- | --- | --- | --- | --- |
| Integration | `D:\Projects\Datanyx'26` | `master` | Authoritative `.ai-context/*` and this tracker; raw datasets; integration | `backend/.env`, `frontend/.env.local` (secrets, ignored), `ml/data/raw/*.csv` (ignored) |
| Claude | `D:\Projects\HydroPulse-Claude` | `claude/implementation` | `ml/`, `backend/` implementation | `ml/.env` (non-secret raw-data path only), `ml/artifacts/*` (ignored) |
| Codex | `D:\Projects\HydroPulse-Codex` | `codex/implementation` | `frontend/`, `db/` implementation | none |

- Raw CSVs are read from the integration workspace through `HYDROPULSE_RAW_DIR`, read-only. They aren't copied or linked.
- Each worktree writes generated artifacts to its own `ml/artifacts/`.
- Worktree copies of `.ai-context/*` and this tracker are snapshots. Always read and write the integration copies.

## Outstanding decisions

| Decision | Raised | Status |
| --- | --- | --- |
| Sarvam multilingual, voice bot, other extras | 2026-11-28 | **Decided:** final phase (M5, task M5-02); kept in docs |
| E3 borewell failure and recommendation engine: design, data sources and milestone placement | 2026-11-28 | **Decided under delegation (D1–D8, `.ai-context/DECISIONS.md`)**: E3 L0 in M2, L1 in M2B, L2 in M4 (L3 roadmap); Action Planner v1 in M2, v2 in M2B; new milestone M2B. User may overrule at approval. |

## Blockers

| ID | Blocker | Owner | Blocks |
| --- | --- | --- | --- |
| — | **Nothing blocks M1A.** | — | — |
| P0-09 | Judging and submission rules unknown | User / organizers | Nothing yet; may add hosting or video requirements |
| REC-01/02 | Primary PDFs unreadable from this environment | User (optional download) | Only `primary` citation level and the A06 volume; actions ship as "reported" or "general guidance" |
| B2 | Phone provider must switch to Twilio Verify; trial sends only to verified numbers | User | M3-03 only |
| B3 | MapTiler key not yet provided | User | M2-04b only (optional) |
| B5 | NWDP intermittently refuses connections | External | Nothing; retry and resume handle it |

Resolved or waived: B1 (pooler string provided and reachable); **S-00 waived by the user 2026-11-28 (risk accepted; see Security notes)**.

## Proposals awaiting evidence

All data-dependent values are listed in [ImplementationPlan §5b](ImplementationPlan.md#5b-deferred-empirical-decisions), with their starting proposal, validation method, milestone and acceptance criterion. Other proposals:

| Proposal | Where |
| --- | --- |
| Hard-invalid \|value\| ≥ 1000 | TRD §5.1 |
| Implausible forecast: \|ΔF\| > 1.5 × max observed \|14-day change\| | TRD §5.2 |
| Baseline ±2 days; ±15-day season window | TRD §5.3 |
| Batch gates: station loss 20%, hard-invalid 10% | TRD §4 |
| Raw retention: newest 4 + referenced, after M2 | TRD §4 |
| 3 km nearby-suggestion radius | UserFlows §4 |
| Max 50 saved areas | Schema §3.16 |

## Files modified

**M1A-01 (2026-11-28, uncommitted, `claude/implementation` worktree):**
- `ml/hydropulse_ml/`: `__init__.py`, `identity.py`, `loader.py`, `stations.py`, `config.py`, `local_run.py`;
- `ml/tests/`: `guards.py`, `synthetic.py`, `local_probe.py`, `local_probe_constants.py`, `test_identity.py`, `test_loader.py`, `test_local_only.py`, `test_raw_readonly.py`;
- `ml/requirements.txt`, `ml/pytest.ini`, `ml/.gitignore`.

**WF-01 (2026-11-28, uncommitted):**
- `AGENTS.md`: dual-agent collaboration section (15 rules);
- `CLAUDE.md`: Claude role section;
- `docs/AgentRules.md`: §6;
- `docs/ImplementationPlan.md`: Owner column, task splits, §2 ownership, contracts, amendments, worktree plan, graphs; dependency references;
- `docs/TRD.md`: §15 contracts registry; split-ID references;
- `docs/Schema.md`: one test-ID reference;
- `docs/ActionSources.md`: task-ID references;
- `docs/TRACKER.md`: this section, status, pending, next actions, gate records, handoff log;
- `.ai-context/PROJECT.md`: filled with stable facts;
- `.ai-context/STATE.md`: framework state and Active claims;
- `.ai-context/DECISIONS.md`: dual-agent section;
- `.ai-context/HANDOFF.md`: new protocol and the WF-05 prep handoff.


| Date | File | Change |
| --- | --- | --- |
| 2026-11-28 | `.ai-context/DECISIONS.md` | Confirmed decisions; revision after the audit (no time limit, roadmap, Twilio Verify, schedule, model scope, evidence quality) |
| 2026-11-28 | `.gitignore` | Ignore `.env` files |
| 2026-11-28 | `backend/.env` | Created; `SUPABASE_DB_URL` switched to the Session pooler (values not recorded here) |
| 2026-11-28 | `frontend/.env.local` | Created (values not recorded here) |
| 2026-11-28 | `docs/reference/*` | Reference images |
| 2026-11-28 | `ml/data/raw/*.csv` | Source data, both files (ignored) |
| 2026-11-28 | `docs/PRD.md`, `UserFlows.md`, `Design.md`, `AgentRules.md` | Revision 2 edits |
| 2026-11-28 | `docs/TRD.md`, `Schema.md`, `ImplementationPlan.md`, `TRACKER.md` | Revision 2 rewrites |
| 2026-11-28 | All eight `docs/*.md` | Revision 3 targeted edits (second audit) |
| 2026-11-28 | `.ai-context/DECISIONS.md`, `STATE.md`, `HANDOFF.md` | Revision 3 section; state and handoff filled in |
| 2026-11-28 | All eight `docs/*.md`, `.ai-context/DECISIONS.md`, `STATE.md`, `HANDOFF.md` | Revision 4: borewell engine, Action Planner, M2B, research track, D1–D8 |

## Features

| Implemented | Remaining |
| --- | --- |
| None (planning phase) | M1–M2: F1–F8, F11 · M3: F9–F10 · M4–M5 roadmap |

## Data findings and issues

| ID | Finding | Status |
| --- | --- | --- |
| DQ1 | No station code; names repeat at different coordinates | Handled: canonical identity + aliases |
| DQ2 | 12+ coordinate points shared by a Hyderabad-district and a Ranga Reddy station with different series | Open: both sides `conflict` until independently confirmed; affects Serilingampally_2 and Madhapur_1 candidates |
| DQ3 | ~16,000 values ≥ 0, ~280 deeper than 100 m, max 2.8 × 10⁶ | Handled: two-tier validation; thresholds reviewed in M1A |
| DQ4 | Duplicate station/time rows: 1,245 (2026) and 1,149 (2021–2025) by station identity; the earlier ~24,000 grouped by station name alone. All 2,297 conflicting timestamps are one station (`st_7e3f920ee0df`) | Handled: collapse or flag conflicting duplicates |
| DQ5 | Irregular timestamps alongside six-hourly | Handled: daily median |
| DQ6 | Non-ASCII names. M1A-01 found both current files **valid UTF-8** (one accented name, 0 bytes needing fallback), unlike the TRD §3 note "some non-UTF-8 names" | Handled: in-memory cp1252 fallback and mojibake repair remain; TRD §3 wording to correct in M1A-05 |
| DQ7 | Kondapur_2 latest 99.93 m, 277 rejected rows | Open: suspect sensor; excluded from pilot |
| DQ8 | Time zone not stated | Open: assumed IST. M1A-04: 2021–2022 mostly on 03/09/15/21, later 00/06/12/18; unexplained |
| DQ9 | Most urban telemetry starts Feb–Sep 2024; Kukatpalli, Kphb, Malkajgiri have 1 prior season year | Accepted: seasonal Watch unavailable for them now |
| DQ10 | Shared-coordinate pairs differing only in precision | Handled: compare at 4 decimal places |
| DQ11 | Positive source values: 56,242 exactly +1.000; 165,917 between +25 and +35 (mostly 2021); meaning unconfirmed | Excluded by the ≥ 0 rule |
| DQ12 | Bachupally floor-like plateau near 74.55 m (24% of days) | Decided (D1): documented limitation. M1B diagnostic: removing plateau cutoffs still fails the gate |
| DQ13 | Bachupally has 29 Monday calibration cutoffs; the interval rule needs 30 | Decided (D4): Mondays kept. M1B: 28 eligible errors with the selected long lags, so no interval |
| DQ14 | No offline source to verify coordinates; all stations `unverified` | Open: user decision D5, before M1C mapping |
| DQ11 | Bachupally latest depth 74.5 m is unusually deep | Open: validate in M1A-04 |

## Bugs

| Found | Fixed |
| --- | --- |
| None yet | None yet |

## Security notes

- **2026-11-29, latest user decision:** existing Supabase credentials may be used without rotation; risk accepted. Supersedes the G6 condition and the conflict entry below. Applying live migrations still needs explicit authorization.

- **2026-11-29 (G6): no live database access until credentials have been rotated.** This replaces the S-00 waiver recorded below and under Blockers.

- **2026-11-29, conflict open:** a Codex entry in DECISIONS records user acceptance of using the credentials without rotation; the user's instruction to Claude the same day requires rotation. Claude follows the latter until the user confirms.

- Dual-agent setup: the unrotated credentials (S-00 waived) would be placed in two worktrees. Recorded as an M1C gate security condition. WF-04 placed no credentials, so the condition now applies when credentials first enter a worktree (M1C). Recommendation: rotate before then.

- 2026-11-28: the Supabase DB password and secret key were shared in chat, and the pooler string reuses the same password. **The user waived rotation (S-00) and accepted the risk.** Mitigation: strict RLS and column grants; rotate before any public deployment.

## Next actions

See "Pending (next)".
