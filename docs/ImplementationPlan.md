# HydroPulse: Implementation Plan

| | |
| --- | --- |
| **Status** | **Approved: revision 4 (2026-11-28).** Post-approval amendments 4.1 are listed in [TRACKER.md](TRACKER.md). |
| **Date** | 2026-11-28 |
| **Time limit** | None. Each milestone ends at a **go/no-go gate**; work proceeds in priority order. |

- **Priority:** P0 = M0–M1 · P1 = M2 · P2 = M3 · P3 = M4–M5.
- **Complexity:** S = small, single concern · M = several files or a test suite · L = multi-step, needs its own review.
- **Status:** `todo`, `in-progress`, `blocked`, `done`, `deferred`.

## 1. Milestones and gates

**Gate rule:** a milestone passes only when all of its **mandatory** criteria hold. Any failed security, data-integrity, leakage or mandatory functional test **blocks** the gate. Optional items, or items with an approved fallback, may be deferred if the fallback works and the deferral is recorded in the tracker. An XGBoost model that fails its release gate is a **valid outcome**, not a failed milestone: the observed-only fallback applies and no accuracy is claimed.

| Milestone | Goal | Mandatory gate criteria | Optional / fallback allowed |
| --- | --- | --- | --- |
| **M0 Phase 0** | Final docs and decisions | Revision 4 approved by the user (**done 2026-11-28**); P0-09 done or limitation recorded; tracker current | — |
| **M1A Data feasibility** | Bachupally: identity, cleaning, daily series, reproducible audit | T-DATA and T-LOCAL pass; audit artifacts saved (M1A-04); suspect thresholds and `min_training_rows` confirmed or changed and recorded (M1A-05); **no Supabase or network access** | If Bachupally fails validation, swap to the next 2022-start candidate |
| **M1B ML proof of concept** | Bachupally XGBoost, backtests, benchmarks, intervals, Watch logic, warning evaluation | T-ML passes, including the **R04 boundary and leakage tests**; evaluation report with model ID; results reviewed with the user | Gate fail → observed-only; too few calibration errors → no interval |
| **M1C One station end to end** | Supabase publication, map, details, history, Report Card, offline JSON | Migrations applied; T-AUTH-1, T-PUB, T-R06 and T-R07 pass; Bachupally works end to end at 360 px and 1440 px; offline JSON fallback works | — |
| **M2 Groundwater MVP** | Qualified pilot, scheduled refresh, list, station search, exploitation layer, Report Card | Mandatory items of the §5 checklist pass; station-name search works without MapTiler; T-ACT-1 passes; L0 shown for every published station | MapTiler place search (needs S-03); exploitation layer may ship as an explicit "unavailable" state; actions whose sources REC-01 couldn't verify ship labelled "general guidance" |
| **M2B Borewell check and society actions** | E3 L1 Borewell check (browser-local), Action Planner v2 (society scope), exceedance reliability on the Report Card | T-BW, T-ACT and T-SIM pass (both evaluators); no request carries profile fields; every shown action has a verified source or the "general guidance" label; caveats shown on every borewell result | Rooftop-harvesting volume only once REC-02 is verified; probability hidden for stations whose forecast failed its gate |
| **M3 Personalization** | OTP, saved areas, account controls, WhatsApp, saved borewell profiles and failure logs | T-AUTH-2 passes, including **R05**; OTP UI flow works with a Supabase test number; no duplicate alert on rerun or crash simulation | Live SMS on the Twilio trial (M3-03) and WhatsApp delivery may be recorded as failed with reasons if the provider limits them |
| **M4 Advanced intelligence** | Rainfall, decline velocity, longer horizons, JalDrishti engines | Each feature beats or matches the existing backtest on identical cutoffs | — |
| **M5 Product expansion** | PWA, mobile app, more channels, wider coverage | Per-release checks | — |

## 2. Dependencies (M0–M2)

```mermaid
flowchart LR
  P007[P0-07 Approval] --> A01[M1A-01 Loader + identity]
  A01 --> A02[M1A-02 Cleaning tiers]
  A02 --> A03[M1A-03 Daily series]
  A03 --> A04[M1A-04 Bachupally audit artifacts]
  A04 --> GA((Gate M1A))
  GA --> B01[M1B-01 Features + leakage guard]
  B01 --> B02[M1B-02 Benchmarks]
  B02 --> B03[M1B-03 XGBoost backtest]
  B03 --> B04[M1B-04 Calibration + intervals]
  B03 --> B05[M1B-05 Watch logic]
  B04 --> B06[M1B-06 Evidence + warning eval]
  B05 --> B06
  B06 --> B07[M1B-07 Evaluation report]
  B07 --> GB((Gate M1B))
  GB --> DB01[M1C-01 Core migrations + grants]
  DB01 --> C02[M1C-02 Pipeline publish]
  C02 --> C03[M1C-03 Frontend shell + map]
  C03 --> C04[M1C-04 Details]
  C02 --> C05[M1C-05 History]
  C02 --> C06[M1C-06 Report Card v1]
  C02 --> C07[M1C-07 Offline JSON]
  C04 --> GC((Gate M1C))
  C05 --> GC
  C06 --> GC
  C07 --> GC
  GC --> M2[M2 tasks]
```

## 3. Task list

### M0: Phase 0

| ID | Task | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- |
| P0-01 | Audit context docs; record decisions | P0 | none | S | done |
| P0-02 | Verify NWDP access; download and profile the 2026 file | P0 | none | M | done |
| P0-03 | Draft the eight Phase 0 docs | P0 | P0-01 | L | done |
| P0-04 | Cross-review the docs | P0 | P0-03 | S | done |
| P0-05 | Download and audit the 2021–2025 file (continuity, seasonal years) | P0 | P0-02 | M | done (throwaway scripts; reproduced in M1A-04) |
| P0-06 | Propose the M1 station and candidate pilot | P0 | P0-05 | S | done (Bachupally provisional) |
| P0-08 | Apply the first external audit corrections (C01–C07, ML, schema, flows, plan) | P0 | P0-04 | L | done (revision 2) |
| P0-10 | Apply the second external audit corrections (R01–R07 and refinements) | P0 | P0-08 | L | done (revision 3) |
| P0-09 | Verify the organizer's judging criteria and submission requirements; if unavailable, record the limitation without inventing requirements | P0 | none | S | blocked (user / organizers) |
| P0-07 | User approval (revision 4) | P0 | P0-10 | S | **done** (2026-11-28) |

### Setup

| ID | Task | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- |
| S-00 | **Rotate the Supabase DB password and secret key** (shared in chat); the user edits `backend/.env` directly. **Urgent**, but it blocks only operations using those credentials (M1C-01 onward), not Phase 0 approval or M1A–M1B. Done = user confirmation + M1C-01 login with the new password + old secret key rejected. | P0 | none | S | **waived by user** (2026-11-28); risk accepted |
| S-01 | Supabase Session pooler string in `backend/.env`; TCP reachability | P0 | none | S | done (login test pending at M1C-01) |
| S-02 | Switch Supabase phone provider to Twilio Verify (trial); add your number as a verified caller ID; add Supabase test numbers | P2 | none | S | todo (user, before M3) |
| S-03 | MapTiler key, restricted to localhost, in `frontend/.env.local` (optional; station search is the fallback) | P1 | none | S | todo (user, before M2-04b) |
| S-04 | WhatsApp sandbox join; `TWILIO_*` in `backend/.env` | P2 | none | S | todo (user, before M3-04) |
| S-05 | `docs/Runbook.md`: env var names, setup, initial import, scheduler, recovery, rollback | P1 | M1C-02 | S | todo |
| G-01 | Authorized **baseline commit** of Phase 0 docs, then commits at each gate (only with user authorization) | P0 | P0-07 | S | todo (needs authorization) |

### Research track (read-only, no code; can run any time after approval, in parallel with M1A–M1C)

| ID | Task | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- |
| REC-01 | Collect and verify the Action Planner sources: CGWB artificial recharge manual and Master Plan 2020; GHMC/HMWSSB rainwater-harvesting rules; Telangana WALTA Act 2002 and rules; HMWSSB treated-water tanker service. Record title, publisher, year, URL and the exact clause used for each action in `docs/ActionSources.md` | P1 | P0-07 | M | **partial**: pass 1 done 2026-11-28 ([ActionSources.md](ActionSources.md)); primary PDFs pending user download |
| REC-02 | Verify a citable IMD normal annual rainfall for Hyderabad and the runoff and efficiency coefficients for the harvesting volume | P1 | P0-07 | S | **partial**: no IMD figure readable; harvesting volume stays hidden |
| BW-R1 | Check the CGWB exploratory-well annexure and the TGRAC well layer: access, terms, and whether they give local water-struck/fracture depths and yields usable as **context** in the Borewell check | P2 | P0-07 | S | todo |
| BW-R2 | Check the HMWSSB tanker dataset: date and section coverage, and whether it could serve as tagged proxy labels for L2 (M4) | P2 | P0-07 | S | todo |

### M1A: data feasibility (Bachupally)

| ID | Task | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- |
| M1A-01 | `ml`: CSV loader (chunked, encoding repair), canonical station identity (Schema §3.1), alias seeding | P0 | P0-07 | M | todo |
| M1A-02 | Two-tier validation and duplicate handling with counts (TRD §5.1) | P0 | M1A-01 | M | todo |
| M1A-03 | Daily medians, staleness, gap and monthly-coverage statistics | P0 | M1A-02 | S | todo |
| M1A-04 | Bachupally audit artifacts in `ml/artifacts/audit/`: full-series plot, monthly coverage, longest gaps, flagged readings list, validation of the 74.5 m depth against its own history, conflicting duplicates, 00/06/12/18 alignment check (IST assumption), training rows with and without the optional long lags, observed-window completeness distribution | P0 | M1A-03 | M | todo |
| M1A-05 | Confirm or adjust the suspect thresholds, `min_training_rows` and the long-lag choice; update TRD/Schema and tracker | P0 | M1A-04 | S | todo |
| T-DATA | Unit tests: identity (incl. distinct IDs for same-name stations), sign flip, tiers, duplicates, daily median, no-valid-reading station | P0 | M1A-03 | M | todo |
| T-LOCAL | R01: local-only mode opens no network or database connection (socket guard) and initializes no Supabase client | P0 | M1A-01 | S | todo |

### M1B: ML proof of concept (Bachupally only)

| ID | Task | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- |
| M1B-01 | Feature builder with an explicit `as_of` cutoff; leakage guard | P0 | M1A gate | M | todo |
| M1B-02 | Benchmarks: persistence, same period last year | P0 | M1B-01 | S | todo |
| M1B-03 | Rolling-origin XGBoost backtest with **purged period boundaries** (R04): dev-only tuning then frozen config, evaluation-period metrics, actual non-overlapping window count, block bootstrap, gate, near-zero-persistence and implausible-output handling; model identity per Schema §3.9 | P0 | M1B-02 | L | todo |
| M1B-04 | Calibration-period interval; evaluation-period coverage check | P0 | M1B-03 | S | todo |
| M1B-05 | Watch logic: baseline ±2 days with same-duration reference, observed completeness, seasonal references (t0 and t0+14), mid-rank percentile, minimum decline, small-sample severity cap, decision table | P0 | M1B-01 | M | todo |
| M1B-06 | Evidence-quality scores (R02 formulas, rounding, bands, ranking); historical warning evaluation per TRD §5.3.6 | P0 | M1B-04, M1B-05 | M | todo |
| M1B-07 | Evaluation report (JSON + Markdown summary + plots) with model version ID, reference-sample sizes and severity-cap effect; review with the user | P0 | M1B-06 | S | todo |
| T-ML | Tests: **R04** leakage at every cutoff and period-boundary purging (no dev target after 2025-03-31, no calibration target after 2025-12-31, selection reads dev only, intervals read calibration only, gate reads evaluation only); decision-table rows; percentile ties and year-wrap; **R02** evidence formulas, rounding and band edges, ranking ties; gate with near-zero persistence; **R03** reproducibility (same seed → same ID; two single-station models on the same files → different IDs) | P0 | M1B-06 | M | todo |

### M1C: one station end to end

| ID | Task | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- |
| M1C-01 | Core migrations (Schema §3.1–3.15 incl. `publication_models`, `model_version_snapshots`, views, grants, triggers, RLS); first DB login via the Session pooler; storage measured | P0 | M1B gate | M | todo |
| M1C-02 | `backend/pipeline`: non-blocking lock, run row, processing fingerprint, resumable fetch + MD5, snapshot states, batch gates, publish transaction (multiple model versions), freshness refresh, crash recovery | P0 | M1C-01 | L | todo |
| M1C-03 | Frontend scaffold (Vite + React + TS), tokens, tab shell, routing, Supabase client, MapLibre + OpenFreeMap + attribution, Bachupally pin | P0 | M1C-02 | M | todo |
| M1C-04 | Details: non-modal panel (desktop) and modal sheet (phone), decision-table labels, stale override, day-14 outlook block, evidence meter, freshness lines | P0 | M1C-03 | M | todo |
| M1C-05 | History tab: feed, chart with gaps, readings table | P0 | M1C-02 | M | todo |
| M1C-06 | Report Card v1 from `v_report_card` (Bachupally, pass or fail) | P0 | M1C-02 | S | todo |
| M1C-07 | Offline-safe JSON export and labelled fallback; test with Supabase unreachable | P0 | M1C-02 | S | todo |
| T-PUB | Tests: failed fetch and failed gate keep the publication; idempotent rerun; revised reading recomputes the day; exactly-one-current; publication with several model versions; each outlook references its exact model | P0 | M1C-02 | M | todo |
| T-R06 | Regression: rollback to a publication with inputs > 7 days old → effective `insufficient_data`, outlook `expired`, rollback banner, no alerts; newer-readings note; expired `target_day` not shown as active | P0 | M1C-04 | S | todo |
| T-R07 | Same MD5 after failed validation, processing or publication → reprocessed; config change → reprocessed; unchanged fingerprint → skipped with freshness refreshed; non-blocking lock exits with code 3; crash after commit → run recovered, no duplicate publication; raw-import rollback deletes bad-only readings | P0 | M1C-02 | M | todo |
| T-AUTH-1 | Anonymous-access tests for every public object; denial for internal tables and columns (`local_path`, `artifact_path`, errors); readings limited to pilot stations | P0 | M1C-01 | S | todo |

### M2: groundwater MVP

| ID | Task | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- |
| M2-01 | Qualify the candidate pilot stations with the M1A checks; resolve or exclude the pending coordinate-conflict stations | P1 | M1C gate | M | todo |
| M2-02 | Per-station vs pooled XGBoost on identical cutoffs; choose on the dev period | P1 | M2-01 | M | todo |
| M2-03 | Multi-station run using the selected training scope and station-level evaluations; PowerShell wrapper; Task Scheduler Monday 06:00 IST; storage re-measured | P1 | M2-01, M2-02 | S | todo |
| M2-04a | Station-name search (no provider), Use my location, nearby-station suggestions, outside-coverage banner | P1 | M1C gate | M | todo |
| M2-04b | MapTiler place search (optional; falls back to M2-04a) | P1 | M2-04a, S-03 | S | todo |
| M2-05 | Map/List toggle with ranked, keyboard-operable list | P1 | M1C gate | S | todo |
| M2-06 | Exploitation layer: verify CGWB/INGRES edition, geometry and terms; loader; legend with year; popup; or an explicit unavailable state | P1 | M1C gate | M | todo |
| M2-07 | Report Card v2: all stations, failures, warning evaluation, unverified stations | P1 | M2-02 | S | todo |
| M2-08 | Accessibility and responsive pass (360 / 1440 px, keyboard, focus, contrast, reduced motion) | P1 | M2-04a, M2-05 | M | todo |
| M2-09 | Playwright smoke test of the main flows | P1 | M2-08 | S | todo |
| M2-10 | E3 L0 area borewell stress: seasonal depth percentile (prior years only) and L0 level per station; stored on issued warnings | P1 | M2-01 | S | todo |
| M2-11 | Action catalog v1 JSON (`backend/config/`), loader into `action_catalog`, Python area evaluator, `issued_actions`, headline from the top action; shared test vectors file | P1 | M2-10 (REC-01 pass 1 suffices; unverified sources ship as "general guidance") | M | todo |
| M2-12 | UI: "What to do" action cards with source chips, borewell-stress chip, "Show water-board actions" in the ranked list | P1 | M2-11, M2-05 | M | todo |
| T-ACT-1 | Python evaluator against the shared vectors; proportionality rules; citation check; issued plan reproducible from stored facts + catalog version | P1 | M2-11 | S | todo |
| V-01 | Verification checklist (§5); tracker updated with results and known issues | P1 | all M2 | S | todo |

### M2B: Borewell check and society actions

| ID | Task | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- |
| M2B-01 | Publish `error_quantiles` per station (calibration-period day-14 errors) and the exceedance reliability report (F16) | P1 | M2 gate | S | todo |
| M2B-02 | Borewell check form, validation and browser-local storage with delete; privacy note | P1 | M2 gate | M | todo |
| M2B-03 | L1 computation in TypeScript: offset, drawdown, Dc/Dy, margins, probability from quantiles, what-if day count, risk band, station-level-only mode | P1 | M2B-01, M2B-02 | M | todo |
| M2B-04 | TypeScript society-scope evaluator using the same catalog and shared vectors; "For your society" section; harvesting volume once REC-02 is verified | P1 | M2B-03, M2-11 | M | todo |
| M2B-05 | Borewell result UI: depth diagram, risk chip, caveat block, accessibility at 360 px and 1440 px | P1 | M2B-03 | M | todo |
| T-BW | L1 math and band-edge tests; no-offset and unknown-drawdown cases; network guard that no request carries profile fields | P1 | M2B-03 | S | todo |
| T-ACT-2 | TypeScript evaluator against the same shared vectors (parity with Python) | P1 | M2B-04 | S | todo |
| SIM-01 | Borewell failure simulator (TRD §5.7.7): synthetic wells from documented ranges on real station series; events per the failure definition; deterministic seed; output only in `ml/artifacts/simulated/` | P1 | M2B-03, M2-01 | M | todo |
| SIM-02 | L2 pipeline demo on simulated logs: XGBoost classifier, leave-one-area-out, isotonic calibration, feature contributions; Report Card section "Simulation self-consistency, not real-world accuracy" plus "collecting real data n/30" | P1 | SIM-01 | M | todo |
| T-SIM | Simulator determinism; definition compliance; isolation (no writes to user tables); real/proxy training rejects simulated rows; labels on every simulated metric | P1 | SIM-02 | S | todo |

### M3: personalization

| ID | Task | Pri | Depends on | Cx | Status |
| --- | --- | --- | --- | --- | --- |
| M3-01 | Migrations: profiles (consent, deletion request), saved_areas, alert_deliveries, `v_my_alert_status`, policies | P2 | M2 gate | M | todo |
| M3-02 | OTP UI and Saved Areas UI, verified with Supabase test numbers (UI flow only, no SMS) | P2 | M3-01 | M | todo |
| M3-03 | Live SMS OTP delivery on the Twilio Verify trial to a verified number; result recorded separately from M3-02 (optional for the gate) | P2 | S-02, M3-02 | S | todo |
| M3-04 | WhatsApp alert step with the delivery state machine; opt-in and consent UI; last-alert status | P2 | M3-01, S-04 | M | todo |
| M3-05 | Account deletion processing in the pipeline | P2 | M3-01 | S | todo |
| M3-06 | `borewell_profiles` and `borewell_events` migrations and RLS; "Save to my account" with storage consent; failure log with separate label consent | P2 | M3-01, M2B gate | M | todo |
| M3-07 | WhatsApp alert includes the saved borewell's L1 band when a saved area goes on Watch (optional) | P2 | M3-04, M3-06 | S | todo |
| T-AUTH-2 | User isolation tests (including borewell tables); **R05**: own alert status visible via `v_my_alert_status`, other users' rows invisible, `provider_message_id`/`error_code` unreadable; duplicate-alert crash simulation | P2 | M3-04 | S | todo |

### M4–M5: planned (deferred)

| ID | Task | Pri | Depends on | Status |
| --- | --- | --- | --- | --- |
| M4-01 | IMD rainfall verification; rainfall features compared on identical cutoffs; adopt only if better | P3 | M2 | deferred |
| M4-02 | Weather-adjusted decline, Theil-Sen + Mann-Kendall velocity, change points | P3 | M4-01 | deferred |
| M4-03 | Validated days-to-critical (beyond the M2B what-if), using 1–6 month forecasts | P3 | M4-02, M4-09 | deferred |
| M4-04 | Rainfall what-if scenarios | P3 | M4-01 | deferred |
| M4-05 | E3 L2 XGBoost failure classifier: **real labels** (the simulated demo is SIM-02 in M2B); starts at ≥ 30 failure + ≥ 30 non-failure periods from ≥ 3 areas; leave-one-area-out; calibrated; shown only if it beats L1 | P3 | M3-06 labels, BW-R2 | deferred |
| M4-05b | E3 L3 survival model (needs approval of a survival library) | P3 | M4-05, age and failure dates | deferred |
| M4-06 | E4 community water stress, including research.md tiers (advisory → tanker → restriction → emergency) as water-board actions | P3 | tanker, population, supply data | deferred |
| M4-07 | E5 waterlogging, nowcast, flood-to-recharge ranking (research.md §5.6) feeding the Action Planner | P3 | terrain, land cover, hotspots, hourly rain | deferred |
| M4-08 | Ground Health Score | P3 | M4-02, M4-06 | deferred |
| M4-09 | 1–6 month outlook (India-WRIS monthly) | P3 | data verification | deferred |
| M4-10 | Automatic live scoring; hash-chained ledger | P3 | live history | deferred |
| M4-11 | Official correction of Hyderabad-district station coordinates | P3 | official station list | deferred |
| M5-01 | PWA install | P3 | M2 | deferred |
| M5-02 | Two-way WhatsApp, voice, Sarvam multilingual, PDF extraction | P3 | templates, Sarvam access | deferred |
| M5-03 | SMS alerts (DLT); separate mobile release; wider coverage | P3 | DLT registration | deferred |

## 4. Risks by task

| Task | Risk | Fallback |
| --- | --- | --- |
| S-00 | Credentials not rotated (waived by user) | Keep RLS and column grants strict; rotate before any public deployment |
| M1A-04 | Bachupally's 74.5 m depth or gaps turn out unreliable | Promote the next 2022-start candidate (Uppal Ghmc or Chengicherla) as the M1 station |
| M1B-03 | XGBoost fails the gate | Valid outcome: observed-only warnings; failure shown on the Report Card |
| M1B-04 | Too few calibration errors | No interval shown |
| M1C-02 | NWDP outage | Archived snapshots; manual browser download |
| M2-06 | No verifiable geometry | Explicit unavailable state |
| M3-03 | Trial SMS not delivered to +91 | Supabase test numbers for the demo; failure documented |
| M3-04 | Sandbox not joined or lapsed | Re-join; delivery shown as failed, not resent blindly |

## 5. Verification checklist (M2 gate)

All items are **mandatory** except those marked *(optional, fallback)*. A failed mandatory item blocks the gate.

- **Data:** snapshot MD5 matches the portal; duplicate rerun adds no rows; a revised value recomputes its day; a forced fetch failure and a forced quality-gate failure keep the publication; the fetch date never replaces the measurement date; a station more than 7 days old shows Insufficient data live, while its issued history is unchanged.
- **Model:** no leakage or boundary crossing (R04); metrics reproduced from artifacts and seed; gate, near-zero-persistence and implausible handling; intervals from the calibration period only; observed and forecast evaluated independently; every decision-table row; ranking order.
- **Experience:** station search with no MapTiler key; place search *(optional, fallback: station search)*; geolocation granted and denied; outside coverage; nearby suggestions don't auto-open; Map/List; warning legend; exploitation legend with year *(optional, fallback: explicit unavailable state)*; attribution visible; panel non-modal and sheet modal focus behaviour; close keeps map state; History gaps; Report Card shows passed, failed and training-unavailable stations; stale, expired and rollback states; empty and failed states; 360 px and 1440 px.
- **Action Planner and borewell stress:** low evidence shows only verify and no-regret steps; no supply-change or tanker step under Low evidence; no recharge pit where the water table is shallow; every action shows a source or "general guidance"; History shows the plan as issued; L0 label says "near this station".
- **Security:** anonymous-access tests pass; internal columns hidden; no `sb_secret` in `frontend/dist`; no phone numbers in logs; credentials rotated.
- **Local delivery:** clean build; the documented run sequence works from scratch; the offline JSON fallback works; tracker updated.

## 5a. Acceptance tests for the second-audit findings

| Finding | Test(s) | Milestone |
| --- | --- | --- |
| R01 credentials and local-only | T-LOCAL (rotation waived by the user 2026-11-28) | M1A |
| R02 evidence quality | T-ML (formulas, rounding, band edges, ranking ties); UI label check in M1C-04 | M1B, M1C |
| R03 multiple model versions | T-ML (distinct IDs); T-PUB (several models per publication, exact model per outlook); Report Card lists training-unavailable stations | M1B, M1C |
| R04 boundary leakage | T-ML boundary and leakage tests | M1B |
| R05 alert-status permissions | T-AUTH-2 | M3 |
| R06 expiry and rollback | T-R06 | M1C |
| R07 retries and unchanged source | T-R07 | M1C |
| Action Planner (rev 4) | T-ACT-1, T-ACT-2 | M2, M2B |
| Borewell engine (rev 4) | T-BW; exceedance reliability report | M2B |

## 5b. Deferred empirical decisions

These are set from real evidence, not in Phase 0. Each keeps its proposal until its milestone records a decision in the tracker.

| Decision | Starting proposal | Validation method | Milestone | Acceptance criterion |
| --- | --- | --- | --- | --- |
| Suspect cleaning thresholds | ≥ 0; > 100 m; 5 m jump vs trailing 24 h | Review flagged Bachupally readings against plots | M1A-05 | Every flagged class reviewed; thresholds recorded with examples |
| `min_training_rows` and long lags | 150; drop lags 21/28 if short | Row counts with and without long lags | M1A-05 | Value recorded; dev-period comparison if lags are dropped |
| Observed completeness | 10 of 15 days | Distribution of valid days per window | M1A-04 / M1B-05 | Share of windows passing reported |
| Seasonal reference adequacy | ≥ 2 years, ≥ 10 values | Distribution of n per station and season | M1B-05 | Reported; eligibility rule applied |
| Minimum meaningful decline | 0.10 m | Realised 14-day change distribution vs sensor noise | M1B-05 | Value justified against noise level |
| Severity thresholds and cap | P90/P95/P99; n ≥ 20 / ≥ 50 | Reference sizes, warning evaluation | M1B-06 | Cap effect reported |
| Evidence weights | 0.50/0.50; 0.35/0.35/0.30 | Sensitivity of rankings to weights | M1B-06 | Ranking changes under ±0.1 weight shifts reported |
| Interval reliability | P10–P90, ≥ 30 errors, 70–90% coverage | Calibration vs evaluation coverage | M1B-04 | Shown only if the criterion holds |
| Release gate | ≥ 15 windows, ratio ≤ 0.95 | Evaluation period | M1B-03 | Gate result recorded (pass or fail) |
| Per-station vs pooled | Per-station | Identical cutoffs, dev period only | M2-02 | Choice recorded with dev metrics |
| Remaining pilot qualification | 7 candidates + 2 pending | M1A checks per station | M2-01 | Each station qualified or excluded with reason |
| Storage and performance | ~100–200 MB estimate | Measure after load | M1C-01, M2-03 | Measured size recorded |
| Rainfall and advanced engines | Deferred | Identical-cutoff backtest | M4 | Adopt only if better |
| L0 stress thresholds | P90 / P75; severity ≥ 2 | Share of station-weeks per level in the evaluation period | M2-10 | Levels not degenerate (no level > 70% of station-weeks); reported |
| L1 submergence and risk bands | 3 m; P ≥ 0.5 / 0.2; margins 2 m / 5 m | Exceedance reliability (F16); review with any real society data | M2B-03 | Reliability reported; bands recorded |
| Recharge-pit depth thresholds | Suitable ≥ 5 m, never < 3 m | REC-01 sources | REC-01 | Thresholds cited or changed |
| Rule thresholds in the action catalog | As in TRD §5.8 | REC-01 sources + shared test vectors | M2-11 | Each threshold cited or marked proposal |
| L2 label threshold | 30 / 30 / 3 areas | Leave-one-area-out stability | M4-05 | Recorded at training time |
| Simulator ranges (well depths, fractures, offsets, drawdown) | Documented proposal ranges | BW-R1 CGWB exploratory-well statistics if accessible | SIM-01 | Ranges listed on the Report Card with their source or "assumed" |

## 6. Release and rollback

- **Release:** the local build plus a published pipeline run, at an authorized commit (G-01).
- **Derived-output rollback:** `db/scripts/rollback_publication.sql` (TRD §12.1).
- **Raw-import rollback:** `--from-snapshot <id>` re-import, creating a new publication.
- **Code rollback:** revert to the last gate commit. This requires G-01 commits; without them, code rollback isn't available, and the tracker says so.
