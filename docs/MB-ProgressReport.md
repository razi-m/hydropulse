# HydroPulse: measured-only backend, contracts and M1B-R2 (completion report)

| | |
| --- | --- |
| **Status** | Authorized credential-free scope carried out and committed on `claude/implementation`; **not merged**. No locked evaluation, no model release, no database access |
| **Date** | 2026-11-29 |
| **Forecasting gate** | **Still failed** (M1B Bachupally, ratio 0.984). Nothing here changes it |
| **Verified by** | The implementer only |

## Headline

- **A local measured-only pipeline works end to end** on the real files: 147 pilot-district stations, 146 areas, warnings, evidence, freshness and unavailable outlooks, in about one minute. **It isn't connected to a database or the frontend yet.**
- **The last model experiment failed.** Predicting departures from the seasonal norm was worse than the seasonal median itself. Speculative model experiments stop.
- **Contracts moved quickly:** CT-03 is agreed; both agents agree CT-10, CT-01 and CT-05, and Codex is writing database migrations locally. CT-02 and CT-04 await Codex.
- **Two things need you:** a conflict about the Supabase credentials, and confirmation of the contract approvals Codex attributes to your directions.

## A. Decisions R-1…R-9

Recorded in `.ai-context/DECISIONS.md`, with the milestone amendment (`MB` tasks in the [plan](ImplementationPlan.md)).

| ID | Decision | Where it stands |
| --- | --- | --- |
| R-1 | Rainfall model not qualified; 2026 test closed | Held |
| R-2 | One residual experiment | Run once; negative (§E) |
| R-3 | Research archived rainfall forecasts | Done; nothing downloaded (§F) |
| R-4 | Stronger criteria for development reporting | Applied to §E; thresholds still to be finalized before any locked test |
| R-5 | 15 stations provisionally | Recorded in `ml/research/candidates.json` with the original screening result |
| R-6 | CT-05, minimum 30 errors | Defined (TRD §15.2); minimum enforced; both agents agree; your confirmation pending |
| R-7 | Separate commits, no merge | Done (§K) |
| R-8 | Manual weekly collection; scheduling prepared | Script and [runbook](Runbook.md); nothing registered |
| R-9 | Publisher e-mail | Final draft; not sent (§J) |

## B. Backend: what runs

From `D:\Projects\HydroPulse-Claude`, with `ml\.venv\Scripts\python -m …`:

| Entry point | Does |
| --- | --- |
| `backend.pipeline.collect weekly` | Official downloads, checksums, immutable archive, provenance |
| `backend.pipeline.run --local-only` | Builds, checks and stores a publication |
| `backend.pipeline.run status` | Current areas with effective status |
| `backend.pipeline.run verify` / `rollback` / `coordinates` | Checksums, rollback, coordinate worksheet |
| `backend.pipeline.rain_export` | Rainfall cell export |
| `backend\scripts\run_weekly_collect.ps1` | Weekly collect and publish; `-Check` is offline |

| Priority item | State |
| --- | --- |
| 1–5 Acquisition, safe download, checksums, archive, provenance | Done (earlier work, committed now) |
| 6 Orchestration | Done: fingerprint, non-blocking lock (exit 3), run records, skip when unchanged |
| 7–9 Stations, daily readings, history | Done: Schema identity and tables |
| 10–12 Warnings, evidence, freshness | Done: existing M1B rule code; read-time rules and 9 shared vectors |
| 13–15 Failed model, unavailable forecast, evaluation report | Done: preserved M1B result; no predicted value anywhere |
| 16 Rainfall processing and export | Done, draft interface |
| 17 Offline export | **Not done:** waits for CT-02 and CT-04 agreement |
| 18 Publication payload | Done, format `publication-draft-1` |
| 19 Retry, idempotency, recovery tests | Done on synthetic files |
| Database writer | **Not done:** needs CT-01, CT-10, migrations and authorization |

Differences from the written specification, recorded in TRD §15.3: the fingerprint also covers station notes, evaluation and rule versions; a forced run with identical input doesn't publish twice. Quality-gate thresholds are still the TRD **proposals**.

## C. Local publication and data-flow check

Publication 1, from the two original files (data to 2026-11-27), stored in `ml\artifacts\publications\`.

| Table | Rows | Table | Rows |
| --- | --- | --- | --- |
| Stations / areas | 147 / 146 | Readings (pilot) | 470,501 |
| Warnings / outlooks | 146 / 146 | Daily levels | 118,835 |
| Model evaluations | 1 (failed) | Source snapshots | 2 |

| Result at issue (2026-11-29) | Areas |
| --- | --- |
| Watch (measured decline) | 10 (8 high, 2 medium evidence) |
| No unusual measured decline | 61 |
| Insufficient data | 75: 39 stale, 29 too few past years, 7 gaps |
| Forecast available | 0 |
| Mappable (verified or plausible location) | **0** |

| Check | Result |
| --- | --- |
| Bachupally warning against the M1B record | Same measurement day, depth, baseline, status, observed state, evidence 100 High, missing days |
| Daily levels against the M1A artifact | All 118,835 rows match to rounding (largest difference 0.001 m) |
| Schema constraints | Payload check passed before commit |
| Rerun | `skipped_unchanged`; one publication |
| Original files | MD5 unchanged |

**Caution on the 10 Watches:** they follow the approved rule, but only Bachupally has had a station audit, and several sit at the 100th percentile. They are measured signals from unreviewed series, at unverified locations.

## D. Contracts (TRD §15)

| Contract | State | Next |
| --- | --- | --- |
| CT-03 status and evidence | **Agreed v1** | — |
| CT-10 observation tables | Both agents agree v1 | Your confirmation |
| CT-01 publication | Both agents agree v1 (measured publication; an identical forced replay publishes nothing) | Your confirmation |
| CT-05 model fields | Both agents agree v1; probability computation stays M2B | Your confirmation |
| CT-02 public reads | Column list proposed (§15.5) | Codex |
| CT-04 offline snapshot | Typing revised to Codex's points (§15.5) | Codex |

Codex cites your directions for its agreements; I haven't received that approval directly, so the registry says "to be confirmed".

| Schema change | State |
| --- | --- |
| S1: `v_current_status` returns every pilot area, coordinates null unless mappable (as written it would return **no rows**) | Accepted by Codex |
| S2–S4: null measurement fields, `l0_stress` and unavailable-trigger values | Accepted by Codex |
| S5: `newer_version_published` | Omitted |

Agreed rule for the future loader: readings that a newer file no longer holds stay in the database and are counted.

## E. Seasonal residual experiment (M1B-R2)

**Method:** XGBoost (absolute error) predicts the 14-day change minus the seasonal median; level features only; same settings, refit dates and development window (targets ≤ 2024-12-31) as M1B-R. Baselines use only earlier years. Protocol and code hashed before the run; one configuration; run once.

**Identical rows:** 17,380 station-cutoffs, 231 stations.

| Method | Error ÷ persistence, pooled (90% interval) | Median station ratio to the seasonal median | Error ÷ seasonal, important declines |
| --- | --- | --- | --- |
| Persistence | 1 | 1.125 | 1.287 |
| Same period last year | 1.191 (1.068–1.341) | 1.245 | 1.021 |
| **Seasonal median** | 0.900 (0.841–0.969) | 1 | 1 |
| Direct XGBoost, levels | 0.899 (0.852–0.949) | 1.014 | 1.075 |
| Direct XGBoost, + past rain | 0.891 (0.849–0.933) | 1.001 | 1.088 |
| **Residual model** | 0.949 (0.869–1.041) | **1.081** | 0.978 |

| Pre-registered requirement (against the seasonal median) | Needed | Result |
| --- | --- | --- |
| Pooled ratio | ≤ 0.95 | **1.055** |
| Interval upper bound | < 1 | **1.082** (lower 1.026) |
| Median station ratio | ≤ 0.95 | **1.081** |

| Breakdown (against the seasonal median, pooled) | Value |
| --- | --- |
| June–October / rest of year | 1.079 / 1.026 |
| 2023 / 2024 | 1.053 / 1.057 |
| Stations better / improved by 5% or more | 13% / 1% |
| 13 pilot-district stations | 1.047; better at 15% |
| Important declines (2,268 cutoffs) | 0.978: slightly better, and best of the methods against persistence (0.760), but far from enough |
| Bachupally (15 cutoffs, outside the training pool) | model 1.006; both it and the seasonal median **worse than persistence** (about 1.06) |
| Plateau-type stations | None in the compared set (the pool excludes flat series); only Bachupally was checked |

**Conclusion:** no meaningful improvement. Per the rule, **speculative model experimentation stops.** The residual model had fewer training rows (179,965 of 231,965 have a baseline) than the direct models; this wasn't varied. The 2026 test stays closed.

## F. Archived rainfall forecasts: feasible, not started

Facts are as each page states them (read 2026-11-29); nothing was downloaded.

| Source | Issue-time forecasts | Coverage and lead | Grid | Access and licence | Fit |
| --- | --- | --- | --- | --- | --- |
| [NOAA GEFS 35-day, dynamical.org](https://dynamical.org/catalog/noaa-gefs-forecast-35-day/) | Yes: `init_time` (00 UTC daily) and `lead_time`; 31 members | 2020-10-01 to present; 3-hourly to day 10, then 6-hourly | 0.25° to day 10; 0.5° resampled after | Zarr; CC BY 4.0; page examples use no credentials | **Best candidate** |
| [NOAA GEFS v12 reforecast](https://registry.opendata.aws/noaa-gefs-reforecast/) | Yes | 2000–2019; 00 UTC; 5 members | Not stated on the page | Public S3, GRIB2 | Doesn't overlap the 2021+ groundwater record |
| [Open-Meteo previous runs](https://open-meteo.com/en/docs/previous-runs-api) | Fixed offsets, not issue records | Mostly from 2024-01; **to day 7** | Not stated | Free tier [non-commercial](https://open-meteo.com/en/terms) | Too short a lead |
| [TIGGE](https://ewds.climate.copernicus.eu/licences/tigge-licence) | Yes (ensembles) | Range not verified | Not verified | Registration, 48 h delay; CC BY 4.0 for NCEP and ECMWF, non-commercial for IMD and NCMRWF | Possible; heavier access |
| [ECMWF open data](https://ecmwf.int/en/forecasts/datasets/open-data) | Yes | Rolling archive; retention not verified | Not verified | CC BY 4.0 | Not for history |
| IMD / NCMRWF archives | — | None found | — | — | Ask the agencies |

| GEFS requirement | Detail |
| --- | --- |
| Variable | `precipitation_surface`: **average rate** since the previous step (kg m⁻² s⁻¹); multiply by step length and sum to get mm |
| Hyderabad | Global grid covers it; about 27 km cells like IMD's, so no ward detail |
| Data volume (**my estimate** from the stated chunk size, uncompressed) | 14 days, one 4° chunk: about 4 MiB per issue date. Mondays 2021–2024: about 0.9 GiB; daily: about 6 GiB; up to four times that if the area spans chunks. Extracted cell values: a few MB |
| Software | Needs new Python packages (Zarr/Icechunk reader): **your approval** |
| To verify first | Model-version changes over the record (not stated on the page); current access route (the page says the old `data.dynamical.org` address ended 2026-09-30) |

**Expectation:** with observed future rain, the earlier diagnostic scored about 0.89 of the seasonal median's error. Real forecasts would keep only part of that, so **passing a 0.95 criterion is uncertain**. Recommendation: don't start now; connect the system first.

## G. Rainfall for the frontend

Export (draft, not a contract): `D:\Projects\HydroPulse-Claude\ml\artifacts\exports\rainfall\imd025-2021-2025\`

| Item | Value |
| --- | --- |
| Files | `cells.json` (centre, bounds, station count), `daily.csv` (`date`, `cell_id`, `rain_mm`), `metadata.json`, `SHA256SUMS` |
| Cells | 15 cells of 0.25° (about 27 km); centres 16.75–17.75 N, 78.00–78.75 E |
| Period | 2021-01-01 to 2025-12-31; 27,390 rows; no missing value in these cells (empty field if missing) |
| Unit | mm per day; the day boundary isn't stated by the source |
| Source and citation | IMD Pune gridded rainfall; Pai et al. (2014) |
| Licence | No formal licence; **permission to show values publicly isn't established** |
| Supported | Cell squares for a date or period; daily, monthly and monsoon totals per cell |
| Not supported | Ward or street rainfall, interpolation, live or forecast rainfall, linking rain to a groundwater change |

If the frontend keeps live Open-Meteo weather: its pages require a visible attribution link, and the free tier is for non-commercial use.

## H. Snapshot collector

Ready for manual weekly use: 11 of 11 archived snapshots verify; the offline `-Check` run passed; the task definition was built in memory and **not registered** ([Runbook §6–7](Runbook.md)). The network collection ran once earlier today; the new script's collection path hasn't been run online.

## I. Coordinate verification

| Status of the 146 pilot areas | Count |
| --- | --- |
| `conflict` (13 shared positions, each a Hyderabad and a Ranga Reddy series) | 26 |
| `unverified` | 120 |
| `plausible` or `confirmed` | **0** |

The excluded 147th station is `unverified`. Worksheet: `D:\Projects\HydroPulse-Claude\ml\artifacts\coordinates\pilot_coordinate_worksheet.csv`. `plausible` still needs a licensed district boundary file; `confirmed` needs publisher or CGWB evidence.

## J. Publisher e-mail

Final draft with the recipient, 15 questions and the table of shared positions: [DataPublisherQuestions](DataPublisherQuestions.md). To `hp.gwd-ts@gov.in` (the dataset contact in official portal metadata). **Not sent.**

## K. Commits and tests

| Commit | Branch | Content |
| --- | --- | --- |
| `5e63186` | claude/implementation | Backend preparation (collector) |
| `1336fc9` | claude/implementation | M1B-R research |
| `fc65713` | claude/implementation | Local publication pipeline, rainfall export, weekly script |
| `11ad17d` | claude/implementation | CT-05 minimum of 30 errors |
| `683a4b4` | claude/implementation | Residual experiment and provisional stations |
| `3066f18` | master | M1B-R documents |
| (this report's commit) | master | Decisions, contracts, plan, runbook, e-mail, this report |

| Test or check | Result |
| --- | --- |
| Backend | **66 passed** |
| ML | **256 passed, 1 deselected** (the M1B real-data rerun, which appends to the preserved evaluation log) |
| M1B artifacts against their backup list | Unchanged |
| Original CSVs; archived snapshots | MD5 unchanged; 11 of 11 verify |
| Each commit | Staged files and a secret-pattern scan checked first |

No dependency was added. Codex's files, the teammate folder, the ZIP and the two document moves weren't staged or changed.

## L. Blockers to a connected system

| # | Blocker | Owner |
| --- | --- | --- |
| B1 | **Supabase credentials:** your instruction to me requires rotation; an entry Codex recorded the same day says you accepted using them without it. I follow the former until you confirm | You |
| B2 | Your confirmation of CT-10, CT-01, CT-05 and S1–S4; CT-02 agreement | You, Codex |
| B3 | Migrations are being written locally; applying them to the live database needs your explicit authorization | Codex, you |
| B4 | Database loader | Claude, after B1–B3 |
| B5 | Frontend bindings to real data | Codex, after CT-02 |
| B6 | Offline snapshot export and fallback | Claude, then Codex, after CT-04 |
| B7 | Coordinate evidence before any station is mapped | You (publisher), Claude |
| B8 | Quality-gate thresholds approval; station review before presenting Watches | You |
| B9 | Rainfall publication terms | You (IMD) |
| B10 | Code isn't on `master` | You (merge authorization) |

## M. Codex handoff

In `.ai-context/HANDOFF.md`: the recorded agreements, the CT-02 and CT-04 questions, payload and export locations, read-time vectors, forecast and rainfall limits, blockers. No review request.
