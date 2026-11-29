# HydroPulse: parallel implementation and integration (completion report)

| | |
| --- | --- |
| **Status** | Six workstreams done and committed on `claude/implementation`; **not merged**. Claude made no live database access. Forecasting gate still **failed** |
| **Date** | 2026-11-29 |
| **Verified by** | The implementers (parent and subagents); no independent review |

## Check first

Codex reports that it **applied migrations 0001–0004 to the live Supabase project** (verified read access, no data loaded), citing your approval, and that you approved S1–S4. It also added those approvals into the decision entry that records your instruction to Claude. **Claude received neither.** Claude hasn't verified the live state, which would need database access.

## A. Credentials

Resolved and recorded: continued use without rotation, risk accepted; rotation gates nothing. Handling, RLS and authorization rules unchanged.

## B. Schema changes S1–S4, for your confirmation

| ID | Exact change | Reason | Consequence |
| --- | --- | --- | --- |
| S1 | `v_current_status` returns one row per pilot area with `coord_status`; latitude and longitude only if `plausible` or `confirmed`, else null | No station is verified; as written the view returns no rows | All 146 areas listed; none on the map today |
| S2 | `measured_at`, `measurement_day`, `latest_depth_m` (warnings and outlooks) and `target_day` may be null | Stations without a valid reading | Shown as insufficient data, no date or depth |
| S3 | `l0_stress` may be null | Borewell stress is later work | Nothing shown |
| S4 | For an unavailable trigger: change, percentile, reference count and years are null | No evidence exists | No values shown |

**What the migrations (`1e9c6e9`) add beyond what you were shown:**

| Addition | Effect |
| --- | --- |
| Public read of `coord_source`, `coord_note`, `quality_note`, also for unmapped stations | More text is public |
| The view returns areas even with no publication | Empty rows possible |
| `target_day` must be measurement day + 14; no measurement forces insufficient data | Stricter |
| Evidence score null exactly when the trigger is unavailable | Stricter |
| **Outside S1–S4:** outlooks have `CHECK (NOT available)` | **Releasing any model will need a new migration** |

No material contradiction with S1–S4 was found.

## C. Contracts

CT-01, CT-02, CT-03, CT-04, CT-05, CT-10: **agreed v1**. CT-06 to CT-09: draft; Codex has asked questions on CT-06, 07 and 08 that aren't answered yet.

## D. Database loader (`62675d9`)

| Item | Result |
| --- | --- |
| Behaviour | One transaction per publication, advisory lock, skip or forced replay without duplicates, rollback, crash recovery, checksum check; refuses available outlooks and non-local hosts |
| Real load (disposable PostgreSQL 18) | 470,501 readings, 118,835 daily rows, 146 areas, 1 evaluation; first load 14–19 s; database about 120 MB |
| Second publication on top | 4 s; no duplicate readings; one current publication |
| Public view | 10 Watch, 61 no unusual decline, 75 insufficient; no coordinates; no available outlook; stored depth equals daily depth everywhere |
| Fixed during integration | A revision was silently ignored when two file versions had the same publish and fetch second |
| Not done | Live mode, database writer role (tested as superuser only), bad-import restore, alerts |

## E. Offline export (`693feb4`)

`ml\artifacts\exports\offline\publication-000002\snapshot.json`, format `offline-1`: 146 areas, 51,338 daily rows (400 days), 1 report-card row, provenance and freshness; deterministic, with checksums; no private columns or six-hourly readings. Codex reports its parser and browser accepted the publication-1 export. Not copied into the frontend.

## F. Coordinates ([report](StationCoordinateReport.md))

| Proposed (nothing applied) | Stations |
| --- | --- |
| `confirmed` | **0**: no independent source found |
| `plausible` | 100: unshared, inside the stated district, consistent across two services **of the same publisher** |
| `conflict` | 26: both portals give each pair one position; 12 of 13 Hyderabad ones fall outside Hyderabad |
| `unverified` | 20: 15 outside their district, 5 with too few matching readings |

All 146 have an India-WRIS station code. 21 of 22 Hyderabad stations in one code block lie outside the district, suggesting a publisher list error (inference). Needs your decisions: statuses, the boundary file's licence, the 100 m tolerance. Questions added to the publisher e-mail.

## G. Station quality ([report](StationQualityReport.md); `6aba1de`)

| Finding (146 areas; thresholds unapproved) | Areas |
| --- | --- |
| Stale / gap over 30 days / low 365-day coverage | 37 / 120 / 36 |
| Latest day rests on one reading (mostly because the files end at midnight on 27 November) | 106 of 109 current |
| Flag share 5% or more | 41 |
| Duplicate or conflicting timestamps; stuck runs of 7 days or more | 0 / 0 |

Every area has at least one flag; the step, shift and seasonal checks are too broad to separate good from bad series.

| Watch area | Observed fall | Concern beyond the one-reading latest day |
| --- | --- | --- |
| Ippalapalle, Pedda Shapoor, Nanakramguda_1 | 0.34, 1.92, 1.19 m | None further found (Nanakramguda_1 has 2 reference years) |
| Nadivanaparthy | 0.39 m | Flagged history; 36 reference values |
| Pirjadiguda | 3.32 m | 32 flagged +1.0 readings in the window; gaps |
| Kapra_1 | 0.49 m | 69% from one midnight reading; a day earlier the fall was 0.16 m, normal |
| Kothapet_2 | 0.63 m | 45% in one day's step; district check also fails (§F) |
| Masab Tank, China Kandiguda | 1.13, 0.95 m | Short reference history |
| Ameerpet_1 | 0.66 m | Position shared with another station |

**No Watch is verified.**

## H. Operations (`0ff801c`)

Seven defect groups fixed (interrupted manifest write, one error aborting a run, no collection lock, resume and disk handling, retrying certificate errors, store corruption handling, log encoding). The weekly script ran online once: all sources succeeded, versions unchanged, nothing downloaded. A small separate download and resume matched its checksum. No task registered. Gaps: no live large download or timeout case, no total download time limit, no failure notification.

## I. M2 preparation ([report](M2-Preparation.md); `1320774`)

Seasonal percentile vectors (they exposed a New Year defect, fixed in `6d5309e`); an unapproved L0 stress proposal, not used by the pipeline. Official mandal categories exist (Telangana assessment 2025) but per-mandal percentages and usable boundaries weren't found, so the layer stays unavailable. The action catalog format is under-specified. Decisions P1–P12 are in the report.

## J. Subagents

| Agent | Work | Result |
| --- | --- | --- |
| A | Loader | 36 tests then; real load |
| B | Export, contracts, S1–S4 comparison | 39 tests |
| C | Coordinate research | Report and per-station file |
| D | Quality screening | 17 tests, report |
| E | Operations | 110 tests then, online run |
| F | M2 preparation | 42 tests, report |
| Parent | Coordination, two producer fixes, loader tie fix, integration check, commits, records | — |

## K. Commits and integrity

| Commit (`claude/implementation`) | Content |
| --- | --- |
| `0ff801c` | Operations |
| `6d5309e` | Percentile and rounding fix |
| `62675d9` | Database loader |
| `693feb4` | Offline export |
| `6aba1de` | Quality screening |
| `1320774` | M2 preparation |

Tests on the committed tree: 246 backend and rule tests pass; the ML suite passed 316 (1 deselected: M1B real-data rerun). Original CSVs unchanged; M1B artifacts match their backup list; 11 of 11 snapshots and both publications verify; staged files and secret patterns checked per commit. `psycopg[binary]` 3.3.9 added (in the approved stack). Coordinate research scripts are saved with its ignored outputs, not committed.

## L. Remaining steps

| # | Step | Owner |
| --- | --- | --- |
| 1 | Confirm or reject Codex's live actions and S1–S4 | You |
| 2 | Authorize the first live publication | You |
| 3 | Decide the database writer role; add a deliberate, certificate-verified live mode to the loader | You, Codex, Claude |
| 4 | Load publication, then check the public views and the frontend against it | Claude, Codex |
| 5 | Decide how Watches are shown while unverified (for example “needs verification”) | You |
| 6 | Coordinate statuses; send the publisher e-mail ([draft](DataPublisherQuestions.md), to `hp.gwd-ts@gov.in`) | You |
| 7 | Rainfall publication terms; merge authorization | You |
