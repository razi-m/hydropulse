# HydroPulse: Technical Requirements Document

| | |
| --- | --- |
| **Status** | **Approved: revision 4 (2026-11-28)**, plus post-approval amendments 4.1: borewell simulator (§5.7.7), source verification levels (§5.8), credential rotation waived (§10). |
| **Date** | 2026-11-28 |
| **Depends on** | [PRD](PRD.md), [.ai-context/DECISIONS.md](../.ai-context/DECISIONS.md) |

Values marked **(proposal)** are starting points. They are confirmed or changed in M1A/M1B against the real data, and each change is recorded in the [tracker](TRACKER.md).

## 1. System architecture

```mermaid
flowchart LR
  subgraph Source
    NWDP[NWDP CKAN API\nTelangana GW telemetry CSVs]
  end
  subgraph Local["Local machine (Windows)"]
    SCHED[Windows Task Scheduler\nMon 06:00 IST + on demand]
    BE[backend/pipeline\nfetch · validate · publish · alert]
    ML[ml/hydropulse_ml\nclean · daily series · XGBoost · backtest · warnings]
    RAW[(HYDROPULSE_RAW_DIR\noriginal datasets · read-only)]
    DL[(HYDROPULSE_DOWNLOAD_DIR\nverified immutable snapshots)]
    ART[(ml/artifacts\nmodels · evaluation reports)]
  end
  subgraph Supabase
    PG[(Postgres + RLS)]
    AUTH[Auth: phone OTP]
  end
  TW[Twilio Verify · WhatsApp sandbox]
  MT[MapTiler Geocoding]
  OFM[OpenFreeMap tiles]
  FE[frontend\nReact + Vite + TS + MapLibre]

  SCHED --> BE
  NWDP --> BE --> DL
  RAW -->|read-only| ML
  DL -->|read-only| ML
  BE --> ML --> ART
  ML --> BE --> PG
  BE -->|M3: Watch alerts| TW
  AUTH -->|M3| TW
  FE -->|publishable key| PG
  FE --> AUTH
  FE --> MT
  FE --> OFM
```

There is no separately deployed application server. The browser reads public data, and (in M3) the signed-in user's own rows, through Supabase PostgREST with RLS. The Python pipeline writes everything else using server-side credentials.

## 2. Technology choices

| Layer | Choice | Reason |
| --- | --- | --- |
| Frontend | React 18 + Vite + TypeScript | Agreed |
| Map | **Leaflet + OpenStreetMap** (current baseline, user decision G7, 2026-11-29; replaces MapLibre + OpenFreeMap “for now”. Other mentions of MapLibre, including the diagram above and Design, are not yet updated) | Adopted frontend baseline; OSM attribution required |
| Search | Local station-name search (no key, built first) + MapTiler Geocoding (`@maptiler/geocoding-control`) bounded to Hyderabad | Station search works without any provider |
| Charts | Recharts | Quick; paired with accessible tables |
| Data and auth | Supabase (Postgres, PostgREST, Auth) | Agreed; RLS for privacy |
| OTP (M3) | Supabase phone auth → **Twilio Verify** (free trial: verified caller IDs only). Fallback: Supabase test phone numbers with fixed codes | Decided 2026-11-28 |
| WhatsApp (M3) | Twilio WhatsApp sandbox, sent by the pipeline | Decided |
| Pipeline | Python 3.11+ (M1B: venv on 3.11.9, versions pinned in `ml/requirements.txt`), pandas, requests, psycopg 3, python-dotenv | |
| Model | XGBoost: regression for the 14-day forecast (M1B); classification for the borewell model L2, only once labels exist (M4) | XGBoost is the only trained algorithm family (amended 2026-11-28, §5.7) |
| Rules | Action Planner: declarative JSON catalog, evaluated in Python (area scope) and TypeScript (society scope) | No ML: there is no outcome data on which actions work (§5.8) |
| Tests | pytest; Vitest + Testing Library; Playwright smoke test (M2) | |
| Scheduling | Windows Task Scheduler, Monday 06:00 IST | Decided |

## 3. Data source (verified 2026-11-28)

| Item | Finding |
| --- | --- |
| Dataset | `ground-water-level-telemetry-daily-telangana-gw` on `nwdp.nwic.gov.in` (CKAN); licence "Other (Open)"; publisher Telangana Ground Water Department |
| Resources | 2021–2025 `a125aa1f-…` (409 MB, MD5 `ca275a72…`); 2026–2030 `ce37832e-…` (95 MB, MD5 `6e2e70cf…` on 2026-11-28, updated daily) |
| Change detection | `package_show` returns `hash` (MD5), `size` and `last_modified`; both MD5s confirmed against downloaded files |
| Access | Public, no login. Intermittent connection refusals (about 20 min on 2026-11-28); retries and HTTP range resume required |
| Columns | `Station`, `District`, `District LGD Code`, `Latitude`, `Longitude`, `Data Acquisition Time`, `Groundwater Level Telemetry 6 Hourly (meter)`, and others mostly `-` |
| Value | Negative metres relative to ground (−13.057 means 13.057 m below ground) |
| Time | `DD-MM-YYYY HH:MM`, no time zone; mostly 00/06/12/18 plus irregular minutes. **Assumed IST; this can't be proven from cadence alone** (see §5.1) |
| Quality (2026 file) | No station code; repeated names at different coordinates; shared coordinates between different series; ~2% values ≥ 0 (6.9% across both files, M1A); extreme values up to 2.8 × 10⁶; 1,245 duplicate rows by station identity (the earlier ~3% grouped by station name alone); one accented station name. Both files are **valid UTF-8** (verified by strict decode, 2026-11-28); the loader still repairs mis-encoded text in memory and flags irrecoverable replacement characters |
| History | 2021-01-01 onward. About 35 pilot-district stations start late 2022 and about 100 start Feb–Sep 2024. 13 `TSGWD_####` keys stopped in Apr 2025. All 134 current keys are identical across both files. |
| Station counts (late-Nov window) | 147 keys by prior same-season years: 0 → 5, 1 → 41, 2 → 62, 3 → 19, 4 → 20 |

These figures come from throwaway audit scripts. M1A reproduces them as committed, re-runnable artifacts.

## 4. Backend: pipeline (`backend/`)

Entry point: `python -m backend.pipeline.run [--force] [--skip-alerts] [--dry-run] [--local-only]`.

| Step | Behaviour |
| --- | --- |
| 1. Lock | `pg_try_advisory_lock(hashtext('hydropulse_pipeline'))`, **non-blocking**. If not acquired, exit immediately with code 3 ("another run active"); no waiting. A scheduled run simply waits for next week; a manual run can be retried. Only while holding the lock, resolve leftover `running` rows (step 10 recovery). |
| 2. Start run | Insert an `ingestion_runs` row (status `running`, trigger). |
| 3. Decide whether to process (R07) | `package_show` gives each resource's MD5. Compute the **processing fingerprint** = SHA-256 of (current MD5 per resource, cleaning-config version, feature-config version, model-config version, pilot-station-config hash). **Skip processing only if** a publication already exists with the same fingerprint (i.e. this exact input and configuration was successfully published). Otherwise process. This covers: changed source; earlier download succeeded but validation, processing or publication failed; any config change; `--force` (always processes). A skipped run still does step 8. |
| 4. Fetch | Reuse a local snapshot if one with the same MD5 exists and verifies, either in `HYDROPULSE_DOWNLOAD_DIR` or among the read-only originals in `HYDROPULSE_RAW_DIR`. Originals are only read, never moved or copied. Otherwise download to `HYDROPULSE_DOWNLOAD_DIR/<resource_id>/<YYYYMMDD>_<md5>.csv`: write a temporary `.part` file with retry and resume, verify the MD5, then rename it into place. Insert `source_snapshots` (`validation_status = 'pending'`). **An existing snapshot file is never overwritten.** If the target exists, verify its MD5: a match means reuse; a mismatch fails the run and keeps the file. |
| 5. Validate | Structural checks and row rules (§5.1). Set the snapshot's `validation_status` to `valid` or `invalid`. **Batch quality gates (proposal):** fail if (a) more than 20% of the pilot stations in the previous valid snapshot are missing, (b) more than 10% of pilot-station rows are hard-invalid, or (c) the latest measurement goes backwards versus the previous valid snapshot. A failed gate keeps the current publication. |
| 6. Process | `ml` builds quality-flagged readings, daily series, forecasts and warnings (§5). |
| 7. Publish | One transaction: upsert readings (newer snapshot wins); recompute `daily_levels` for every affected station-day; insert the `publications` row (with `processing_fingerprint`, `kind = 'normal'`, `run_id`), its `publication_snapshots` and `publication_models` links, the `model_versions` and `station_model_evaluations` rows, and the `issued_outlooks` and `issued_warnings`; switch `is_current`. A deferred constraint trigger asserts exactly one current publication at commit. Any error rolls back. |
| 8. Freshness refresh | Always runs, even on skipped or failed runs: update `public_refresh_status` (last attempt, last success, last source change, latest downloaded / validated / published MD5, per-resource latest measurement). Current staleness and validity are **computed at read time** (§5.3.5). |
| 9. Alerts (M3) | See §5.6. Only for a publication created in this run (`kind = 'normal'`). |
| 10. Finish and recovery | Mark the run `succeeded`, `skipped_unchanged`, `failed` or `quality_gate_failed`, with counts and a sanitized error. **Crash recovery** (next run, while holding the lock): a `running` row **with** a committed publication (`publications.run_id`) becomes `succeeded` with note "recovered after crash"; alerts for that publication are then evaluated normally (idempotent per §5.6). A `running` row **without** a publication becomes `abandoned`. |

Snapshot states (R07): **latest downloaded** = newest `source_snapshots` row; **latest validated** = newest with `validation_status = 'valid'`; **latest published** = snapshots linked to the newest `kind = 'normal'` publication. All three are shown in run logs and in `public_refresh_status` (MD5s and dates only).

**Local-only mode (R01).** `--local-only` (used for all of M1A–M1B) reads the original datasets in `HYDROPULSE_RAW_DIR` (default `ml/data/raw/`) **read-only**, and writes Parquet and JSON only to `ml/artifacts/`. It **does not initialize any Supabase client, open any database connection, or call any external service**. That is why M1A–M1B don't depend on the Supabase credentials or their rotation. A test asserts that local-only mode makes no network calls.

**Data directories (user decision 2026-11-28).**

- **`HYDROPULSE_RAW_DIR`** (default `ml/data/raw/`) holds the original datasets. They are opened in read-only mode, and encoding repair and cleaning happen in memory. Nothing in this directory is ever written, overwritten, renamed or deleted, including by retention. Enforced by **T-RAW-RO** (§14).
- **`HYDROPULSE_DOWNLOAD_DIR`** (since 2026-11-29: `snapshots/` under `HYDROPULSE_DATA_DIR` = `D:\Projects\HydroPulse-Data`, outside both worktrees; rainfall is in `rainfall/` beside it) holds future downloads. Snapshots there are checksum-verified, versioned by resource, date and MD5, and immutable once verified; they're never overwritten.
- The configuration is finalized in **M1C-00**, before M1C-02.
- Both directories and all generated data stay Git-ignored (`/ml/data/*`, `/ml/artifacts/*`).

**Raw retention (proposal):** keep every downloaded snapshot until M2 sign-off. Afterwards, keep the newest 4 per resource in `HYDROPULSE_DOWNLOAD_DIR`, plus any snapshot linked to a publication or model version. Snapshots are never edited. Original datasets in `HYDROPULSE_RAW_DIR` are never deleted.

Credentials in `backend/.env`: `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_DB_URL` (IPv4 Session pooler, `aws-1-ap-southeast-1`; reachability verified 2026-11-28), and in M3 `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM`, optional `PUBLIC_APP_URL`.

## 5. ML (`ml/`)

`ml/hydropulse_ml/` holds pure functions (DataFrame in, DataFrame out), with no network or database access. Each function that uses history takes an explicit `as_of` cutoff.

### 5.1 Cleaning, identity and daily series

- **Station identity:** a single canonical algorithm, defined in [Schema §3.1](Schema.md#31-stations). Used by both pipeline and ML.
- **Depth** in metres below ground = −(source value).
- **Two-tier validation** (thresholds validated in M1A before M1B; C07):

| Tier | Rule | Handling |
| --- | --- | --- |
| Hard-invalid | Unparseable timestamp; non-numeric value; \|value\| ≥ 1000 (sentinel-like, e.g. 2.8 × 10⁶) | Rejected, counted, not stored |
| Suspect | Source value ≥ 0 (water at or above ground); depth > 100 m (proposal); jump > 5 m vs the **trailing** 24 h median, past-only (proposal) | Stored with `quality_flag`, excluded from daily levels and modelling by default, listed in the M1A review |
| Duplicate | Same station and timestamp in one file | Values within 0.01 m collapse to one. Conflicting values store the median with flag `conflicting_duplicate`, excluded from modelling until reviewed. Across snapshots, the newer snapshot wins (a government revision). |

- **Daily level** = median of `ok` readings per IST calendar day, with `n_readings`. Gaps are never filled.
- **Time zone:** treated as IST (A1). M1A checks the 00/06/12/18 alignment and documents that the assumption shifts day boundaries by at most 5.5 h if wrong. Recorded as a limitation, not a verified fact.
- **Coordinates and identity** (`coord_status`):
  - `plausible`: inside its district's bounding box and not shared with another series. This is **not** independent confirmation of identity.
  - `confirmed`: ownership of these coordinates by this series is confirmed by an independent source (official station list, CGWB/India-WRIS metadata, or Neer Vazhvu provenance), with the citation stored.
  - `conflict`: shared at 4 decimal places with a different series.
  - `unverified`: not yet assessed, or outside plausible bounds.
- **Map display:** `plausible` and `confirmed` stations are mapped, with provenance shown ("Location as reported by the source" vs "Location confirmed by <source>"). `conflict` and `unverified` stations are not mapped. A matching locality name never counts as confirmation.
- **No automatic merging:** series are never merged by name. A relocated well, or a changed name or coordinates in the source, creates a new station; an alias linking two keys is added only manually, with cited evidence (Schema §3.2). Corrected display coordinates never change the station ID.
- **No valid measurement:** a station with no `ok` reading has `last_measured_at = null`. It is excluded from modelling and shows Insufficient data with "No valid readings yet".

**M1A evidence and approved decisions (2026-11-29, see [M1A-GateReview](M1A-GateReview.md)).**

- **Approved for initial modelling (D2):** sentinel, ≥ 0, > 100 m, 5 m jump and 0.01 m duplicate thresholds (the "proposal" marks in the table above are superseded).
- **Station notes (D1, D6):** Bachupally's plateau is a documented limitation (diagnostic reporting only); `st_7e3f920ee0df` is excluded from the pilot. Notes are in `ml/station_notes.json`.
- **Coordinates (D5):** independent verification is required before mapping.
- As implemented (`ml/`, config `clean-v1`): rows with missing fields are hard-invalid; one flag per reading in the order conflicting, ground, depth, jump; jump-flagged readings remain in the trailing reference; the later file in name order is the newer snapshot.
- All conflicting duplicates come from one station (`st_7e3f920ee0df`).
- 2021–2022 readings fall mostly on 03/09/15/21 of the recorded clock, moving to 00/06/12/18 later. IST remains an assumption.
- Bachupally: 939 core-lag rows (858 with long lags); 150 training rows first available 2024-02-17; 29 Monday calibration cutoffs, below the 30 needed for an interval; a floor-like plateau near 74.55 m.

### 5.2 Forecast: XGBoost (decided)

| Item | Specification |
| --- | --- |
| Target | `D(t0 + 14) − D(t0)`, where D is the **daily median depth** and t0 is the station's last day with a valid daily median. The model never uses individual six-hourly readings directly. It predicts **only the day-14 endpoint**, not intermediate days. |
| Features | Daily median depth at **core lags** 0, 1, 2, 3, 7, 14 and **optional long lags** 21, 28; 7- and 14-day changes; day-of-year sin/cos; days since last valid daily median. All computed only from data ≤ cutoff. No rainfall in the MVP. |
| Missing values | **Never fabricated.** A row missing any core lag is dropped. If too few rows remain (below `min_training_rows`), the optional long lags are removed from the feature set rather than filled from nearby days. Any alternative (e.g. nearest-day substitution) may only be evaluated on development results, and the choice is recorded. |
| `min_training_rows` | One configurable value for all stations **150** (approved 2026-11-29, D3). Long lags stay available; the feature set is selected on development data. Acceptance: per-station counts with and without long lags in the M1A report; the chosen value recorded in the tracker. |
| M1B scope | **Bachupally only**, trained only on its own history. |
| M2 scope | Compare per-station and pooled training on identical cutoffs; choose using **development-period** results only. |
| Benchmarks | Persistence (change = 0); same period last year where data exists |
| Periods (Bachupally) | Periods are defined on **forecast cutoffs and their target days**, with purging at boundaries (R04). **Development:** cutoff ≥ 2023-01-01 **and** target ≤ 2025-03-31. **Calibration:** cutoff ≥ 2025-04-01 **and** target ≤ 2025-12-31. **Evaluation:** cutoff ≥ 2026-01-01 **and** target ≤ latest valid day. Weekly cutoffs are **Mondays** (approved D4); t0 is the cutoff day, which must have a valid daily median. A cutoff whose 14-day target would cross into the next period is **purged** (scored in neither period). |
| Training at each cutoff | Training rows are only those whose **target day ≤ cutoff**, so their outcome is known at the cutoff. They may come from earlier periods. Suspect flags, features, missing-value handling and seasonal references use only data ≤ cutoff. |
| Selection discipline | Hyperparameters and the feature set are chosen on **development** results only, then frozen. Interval widths come from **calibration** errors only. The release gate uses **evaluation** errors only. The evaluation period is scored once per frozen configuration and is never used for repeated tuning. If a configuration changes after evaluation results were seen, the tracker records it and the Report Card labels the evaluation "re-used after configuration change". |
| Overlap | Weekly cutoffs have overlapping 14-day targets, so errors are autocorrelated. MAE uses all weekly evaluation cutoffs. The gate's sample size is the **actual count of non-overlapping windows**: starting from the first evaluation cutoff, greedily select cutoffs at least 14 days after the previously selected one, each with a valid target. Uncertainty on the MAE ratio uses a **14-day block bootstrap**. |
| Metric | Day-14 MAE (m); ratio R = MAE_xgb / MAE_persistence; skill = 1 − R |
| Release gate | On the evaluation period: ≥ 15 non-overlapping windows **and** R ≤ 0.95 (both proposals). If MAE_persistence < 0.01 m, R is undefined: the gate fails with the reason "persistence error near zero; skill undefined", and the station is flagged **for review**. A flat series is **not** assumed to be a faulty sensor; it may be a stable aquifer. The bootstrap 90% interval of R is reported alongside. **A failed gate is a valid experimental outcome**: the station uses the observed-only fallback, and no accuracy is claimed. |
| Implausible output | Suppress the outlook (reason "implausible forecast") if the predicted depth ≤ 0, or \|ΔF\| > 1.5 × the station's largest observed \|14-day change\| (proposal) |
| Interval | Empirical 10th/90th percentiles of **calibration-period** day-14 errors, added to the point forecast. Shown only if there are ≥ 30 calibration errors **and** evaluation-period coverage of the 80% interval is within 70–90%. Otherwise no interval is shown. |
| Live forecast | Retrain on all data ≤ latest measurement, with the evaluated hyperparameters. The interval keeps its calibration-period width. |
| Reproducibility | Model identity per [Schema §3.9](Schema.md#39-model_versions): station identity (single-station) or training-subset fingerprint (pooled), training scope, source MD5s, cleaning/feature/model-config versions, hyperparameters, random seed, training cutoff and code version. Two single-station models trained on the same files therefore get different IDs. Artifacts: model file, feature config, evaluation JSON, plots. |
| Revised data caveat | As-of copies of earlier source files don't exist, so backtests use the latest imported values and are labelled **retrospective (latest-revision data)**. |

**M1B evidence (2026-11-29, awaiting the gate decision; see [M1B-EvaluationReport](M1B-EvaluationReport.md)).**

- Bachupally **failed the release gate**: evaluation ratio 0.984 (gate ≤ 0.95), MAE 0.488 m vs persistence 0.496 m, 22 non-overlapping windows, 90% bootstrap interval 0.81–1.21. **No interval**: 28 calibration errors. No proposal or threshold above was changed.
- Selected on development data: long lags, depth 4, 100 trees, learning rate 0.03 (`ml/model_config.json`, pre-registered). 0 of 24 candidates beat persistence in development.
- As implemented where this section is silent: candidates are compared on cutoffs common to all, ties go to the simpler one; "days since last valid daily median" is constant 1 because lag 1 is required; a seasonal window wrapping New Year counts toward the earlier year; lead time searches the observed trigger up to 14 days after an event ends; evidence age is in whole days.

**M1B-R development evidence (2026-11-29; experimental, targets ≤ 2024-12-31; see [M1BR-ProgressReport](M1BR-ProgressReport.md)).** Past rainfall added no meaningful skill; the best pooled model tied a seasonal-median benchmark, which itself meets ratio ≤ 0.95 against persistence at about two-thirds of stations. Stronger release criteria are **proposed, not approved**. Nothing in this section changes.

**M1B-R2 (2026-11-29, development only; [MB-ProgressReport §E](MB-ProgressReport.md)).** Predicting departures from the seasonal median was worse than the median itself (pooled ratio 1.055, 90% interval 1.026–1.082). Speculative model experiments are stopped. Nothing in this section changes.

### 5.3 Watch rule (E2 MVP)

#### 5.3.1 Windows

- t0 = last day with a valid daily median (D). Stations with no valid daily median are `insufficient_data` ("No valid readings yet").
- **Observed baseline:** b = the valid day nearest to t0 − 14, within ±2 days (proposal); ties go to the earlier day. The actual duration **d = t0 − b** (12–16 days) is stored. ΔO = D(t0) − D(b). No baseline → observed trigger `unavailable`.
- **Observed completeness (proposal):** at least 10 of the 15 days in [t0 − 14, t0] must have a valid daily median. Otherwise the observed trigger is `unavailable` ("too many gaps in the last 14 days").
- Forecast change ΔF = predicted D(t0 + 14) − D(t0), always over exactly 14 days. `unavailable` if the gate failed, the output is implausible, or no model could be trained.
- Positive Δ means the water level is falling.

#### 5.3.2 Seasonal reference

- **Observed** trigger: reference built around the day-of-year of **t0**, using realised changes of the **same duration d** as the observed change. Changes of different lengths are never compared. **Forecast** trigger: around the day-of-year of **t0 + 14**, using 14-day changes.
- Reference values: realised changes in **prior years only** (before the year of t0, and before any backtest cutoff), whose end date falls within ±15 days of that day-of-year (wrapping across the year end). Both endpoints must be valid daily medians.
- **Eligible** only if at least 2 distinct prior years contribute **and** there are ≥ 10 reference values (proposal). Otherwise the trigger is `unavailable` with the reason "not enough past years".

#### 5.3.3 Percentile and threshold

- Mid-rank percentile: p = 100 × (count(ref < Δ) + 0.5 × count(ref = Δ)) / n.
- A trigger is **unusual** when p ≥ 90 **and** Δ ≥ 0.10 m (minimum meaningful decline, proposal). A recovering or flat level (Δ < 0.10 m) is never unusual, whatever its percentile.
- Otherwise the trigger is **normal**.
- Severity bands (proposal): 1 = p 90–<95, 2 = 95–<99, 3 = ≥ 99. Severity = the highest band among unusual triggers.
- **Small-sample limitation:** with n reference values, one value moves p by about 100/n points. With n = 10–20, the P95 and P99 boundaries rest on one or two values, so they aren't statistically meaningful. Proposal: band 2 requires n ≥ 20 and band 3 requires n ≥ 50; otherwise severity is capped at the highest supported band, with the note "severity capped: small reference sample". M1B reports the distribution of n per station and season. Acceptance: the cap rule is applied, and its effect is reported.

#### 5.3.4 Decision table (evaluated independently per trigger)

| Observed | Forecast | Status | Shown as |
| --- | --- | --- | --- |
| unusual | unusual | `watch` | Watch: observed and forecast decline |
| unusual | normal / unavailable | `watch` | Watch: observed decline |
| normal / unavailable | unusual | `watch` | Watch: forecast decline |
| normal | normal | `no_unusual_decline` | No unusual decline detected (measured or forecast) |
| normal | unavailable | `no_unusual_decline` | No unusual measured decline · Outlook unavailable |
| unavailable | normal | `no_unusual_decline` | No unusual decline in the forecast · Measured evidence unavailable |
| unavailable | unavailable | `insufficient_data` | Insufficient data |
| any (station stale) | any | `insufficient_data` | Insufficient data: no new readings since <date> |

Both `observed_state` and `forecast_state` are stored on each issued warning. Every row of this table is a unit test. The wording "No unusual decline detected" is used **only** when both triggers are normal; with one trigger unavailable, the label names which evidence is missing and gives no blanket reassurance.

#### 5.3.5 Timestamps, staleness, expiry and rollback (C02, R06)

Four different times are kept apart:

| Time | Field | Meaning |
| --- | --- | --- |
| Latest station measurement | `stations.last_measured_at` | Newest valid reading now in the database (live) |
| Input measurement | `issued_*.measured_at`, `measurement_day` | The reading the issued warning or outlook was computed from |
| Publication time | `publications.published_at` | When the result was published |
| Forecast target | `issued_outlooks.target_day` | t0 + 14 |

Read-time rules in `v_current_status` (now = `now()` in IST):

1. **Station stale:** now − `last_measured_at` > 7 days → effective status `insufficient_data` ("No new readings since <date>").
2. **Issued input stale:** now − issued `measured_at` > 7 days → effective status `insufficient_data` ("Latest warning was based on readings from <date>; awaiting a new publication"). This applies **even if the station has newer readings**, e.g. after a rollback.
3. **Outlook active** only if today ≤ `target_day` **and** rule 2 doesn't apply. Otherwise it is `expired`: not shown as an active outlook, only in History.
4. **Newer readings:** if `last_measured_at` > issued `measured_at`, details show "Newer readings exist since this warning was issued (<date>)".
5. **Rolled-back or older publication:** if the current publication isn't the newest `kind = 'normal'` publication, the UI shows a banner: "Showing an earlier publication (issued <date>)".
6. **Alerts** are only evaluated for a publication created by a normal run in that same run, never for a rollback switch, and never for stale or expired inputs.

Issued records are never modified. Effective status is derived at read time.

#### 5.3.6 Historical warning evaluation (retrospective)

At each weekly evaluation cutoff c with an eligible forecast reference, the **realised event** is whether the realised 14-day change from c to c + 14, judged by the §5.3.3 rule with prior-year references, is unusual.

| Outcome | Definition |
| --- | --- |
| Hit | Forecast trigger `unusual` **and** realised event unusual |
| False alarm | Forecast trigger `unusual` **and** realised event not unusual |
| Miss | Forecast trigger `normal` **and** realised event unusual |
| Correct quiet | Forecast `normal` and realised not unusual |
| Forecast unavailable | Forecast trigger `unavailable` (gate failed, implausible, ineligible). Counted separately, **never as a miss or a hit**. Realised events in this group are reported as "events without a forecast". |

- **Event lead time:** consecutive cutoffs with realised-unusual outcomes form one event. Lead time = (first cutoff at which the **observed** trigger is unusual for that event) − (first cutoff at which the **forecast** trigger was unusual for it), in days. Positive means the forecast warned earlier. Reported per event.
- **Reported:** counts of each outcome, precision and recall with counts (events are few), and lead times. Shown on the Report Card as retrospective. No minimum target is set for the MVP.

### 5.4 Evidence quality (replaces "confidence"; proposal)

This is a 0–100 **evidence-quality** score describing the inputs behind a trigger. It is **not** a probability that a warning or forecast is correct.

| Component (each bounded to [0, 1]) | Definition | Observed weight | Forecast weight |
| --- | --- | --- | --- |
| Freshness F | Measured **at issue time**: 1.0 when the input is ≤ 2 days old at publication, falling linearly to 0 at 7 days | 0.50 | 0.35 |
| Completeness C | Share of days with a valid daily median in the 28 days to t0 | 0.50 | 0.35 |
| Model skill S | clamp(skill / 0.3, 0, 1) on the evaluation period | — | 0.30 |

- **Formulas:**
  - Observed evidence = **100 × (0.50F + 0.50C)**
  - Forecast evidence = **100 × (0.35F + 0.35C + 0.30S)**
- **Rounding:** compute unrounded, then round half up to an integer 0–100. That integer is stored and used for both display and classification.
- **Bands:** **High** score ≥ 75 · **Medium** 50 ≤ score < 75 · **Low** score < 50. So 78 is High and 74 is Medium. Low-evidence Watches are labelled "Needs verification".
- **Separate scores:** observed and forecast evidence are stored separately and shown separately when both triggers are active. The headline band is the band of the trigger that set the severity.
- **Three different facts, never merged:**
  - **evidence quality at issue** (the stored score, labelled "at issue");
  - **current freshness**, computed live: "Latest measurement: 3 days ago";
  - **missing readings**, the actual count: "6 of the 28 days to 27 Nov had no valid reading".
- **Deterministic ranking:**
  1. Effective status group (Watch → Insufficient data → No unusual decline).
  2. Severity band (descending).
  3. Evidence score of the severity-setting trigger (descending). If both triggers share the top band, use the higher of the two scores.
  4. The other trigger's score (descending; unavailable sorts last).
  5. `display_name` ascending.
  6. `station_id` ascending.

### 5.5 Headline action

Superseded on 2026-11-28 by the Action Planner (§5.8). From M2, the headline `action_text` is the top-ranked **area** action from §5.8. The table below is the **M1B–M1C fallback**, used before the catalog exists.

| Situation | Action text (draft) |
| --- | --- |
| Watch, High/Medium evidence | "Check recent borewell output and review backup supply options for the coming weeks." |
| Watch, Low evidence | "Signal needs verification. Compare with your own borewell readings before acting." |
| No unusual decline | "No action needed now. Keep monitoring." |
| Insufficient data | "Recent readings are missing or not enough history exists. Treat this area's status as unknown." |

### 5.6 WhatsApp delivery (M3)

1. **Candidates:** warnings in a publication created **in this run** (`kind = 'normal'`, or recovered per §4 step 10) with `is_new_watch`, whose inputs are not stale (§5.3.5 rules 1–2), where the owner has `whatsapp_opt_in` with current consent. Rollback switches never produce alerts.
2. **Before sending:** insert `alert_deliveries` with status `pending` (unique per user, warning and channel). An existing row means skip.
3. **Send** through Twilio. Then update the row to `sent` (with the message SID) or `failed` (sanitized error code).
4. **On the next run:** `pending` rows older than 30 minutes become `unknown` and are **not** resent automatically, so a crash can't produce a duplicate. `failed` rows with a definite non-delivery error are retried at most twice.
5. **Message content** is self-contained (area, trigger, evidence, action, measurement date). A link is added only when `PUBLIC_APP_URL` is set, because `localhost` won't open on a phone.

### 5.7 Borewell engine (E3)

Answers "is my borewell at risk?" in layers. Each layer claims only what its data supports. This follows research.md §5.3 (L1 → L2 → L3), with the corrections below.

#### 5.7.1 Failure definition (decided under delegation, 2026-11-28)

A borewell **fails** when it can't meet the society's stated minimum need:
- **Dry:** no water at the pump for ≥ 3 consecutive days (N = 3).
- **Low yield:** output below the society's stated minimum for ≥ 7 consecutive days.

**Mechanical faults** (motor, cable, pipe, like the motor breakdown in the organizer's article) are **excluded**. Groundwater data can't predict them, and the UI says so.

**Horizon:** H = 14 days for L1, matching the forecast. For L2 it is 90 days (proposal), once labels allow.

#### 5.7.2 Hard-rock caveat (applies to every layer)

- Hyderabad's aquifer is weathered granite over fractured rock. Water enters a borewell through a few fractures, the "water-struck" depths in the driller's log.
- A well usually weakens as the water level falls past those fractures, long before the level reaches the pump.
- The level inside a pumping well sits below the resting level by an unknown **drawdown**.
- A station measures the resting level **near the station**, not inside any society's well.

Therefore:
1. Pump depth minus station level is **never** shown on its own as a safety margin. With pumps often 100–200 m deep and station levels 2–75 m, it would falsely reassure.
2. A well-specific result needs at least one of the society's own measurements.
3. Every result names the station used and its distance.

#### 5.7.3 L0 Area borewell stress (no user data) · M2

Facts per station at issue time:
- seasonal depth percentile = percentile of D(t0) among all **prior-year** daily medians within ±15 days of t0's day-of-year;
- Watch status and severity;
- evidence band;
- exploitation category, if available.

| Level (proposal) | Condition |
| --- | --- |
| **High** | Watch with severity ≥ 2, or Watch with seasonal depth percentile ≥ 90 |
| **Elevated** | Any Watch, or seasonal depth percentile ≥ 90, or exploitation critical/over-exploited with percentile ≥ 75 |
| **Normal** | None of the above, with an eligible history (≥ 2 prior years) |
| **Not assessable** | Effective status `insufficient_data`, or fewer than 2 prior years |

Labelled "**Borewell stress near this station**", never "your borewell". Stored on the issued warning (`l0_stress`, `season_depth_percentile`).

#### 5.7.4 L1 Borewell check (the society's own data, browser-local) · M2B

| Input (entered by the user) | Required | Use |
| --- | --- | --- |
| Station: nearest is preselected, may pick another within 3 km; distance shown | yes | evidence source |
| Pump setting depth (m) | yes | dry-risk depth |
| Water-struck depths from the driller's log (m, list) | recommended | yield-risk depths |
| Drilled depth (m) | optional | sanity check (pump < drilled) |
| Own resting water level (m) and the date measured | recommended | station-to-well offset |
| Own pumping water level (m) | optional | drawdown |
| Minimum daily need (kL), typical pumping hours, sump size | optional | Action Planner |
| Past dry or low-yield episodes (dates) | optional | context; labels in M3 |

Until M3, inputs are stored **only in the browser** (localStorage), with a "Delete my borewell data" button. No profile data is sent to any server.

**Computation** (all depths in m below ground):
- Offset **o** = own resting level − station D on the same day (±3 days). Unavailable if no match.
- Drawdown **s** = pumping level − resting level. If unknown, s = 0 and the result says "pumping drawdown unknown: real risk is higher".
- Estimated pumping level now: P0 = D(t0) + o + s.
- Dry-risk depth **Dc** = min(pump depth − 3 m submergence (proposal), deepest water-struck depth if given).
- Yield-risk depth **Dy** = shallowest water-struck depth deeper than P0, if any.
- Margins: M_dry = Dc − P0; M_yield = Dy − P0.
- **Exceedance probability**, only if the station's forecast passed the gate: share of calibration-period day-14 errors e (from `error_quantiles`) for which D̂(t0+14) + e + o + s ≥ Dc. The same is done for Dy. Shown rounded to 5%, as "based on N past forecast errors".
- **"If the recent rate continued"** (a what-if, not a forecast): if the observed rate r = ΔO / d ≥ 0.10 m per 14 days, the days until M_dry reaches 0 at rate r, capped at "more than 60 days". This is research.md's Days-to-Critical, using the society's own critical depth.
- **Without o:** "Station-level context only". The station level and trend are shown against the user's depths, explicitly **not** as a well estimate, with no probability.

| Risk band (proposal) | Condition |
| --- | --- |
| **High** | P(dry by day 14) ≥ 0.5, or M_dry at day 14 < 2 m |
| **Elevated** | P(dry) ≥ 0.2, or M_dry < 5 m, or M_yield < 2 m |
| **Low** | Otherwise |
| **Not assessable** | Required inputs missing, or station effective status `insufficient_data` |

**Validation:** well-specific accuracy can't be measured without labels, and the UI says so. What **is** validated is the station-level exceedance probability on the evaluation period: a reliability table and Brier score against the seasonal base rate, for thresholds 0.25–2 m deeper than the current level. Shown on the Report Card.

#### 5.7.5 L2 Learned failure model · M4, gated on labels

- **Algorithm:** XGBoost **classifier** (amended model rule). Explanations use XGBoost's built-in feature contributions, with no extra dependency.
- **Labels:**
  - borewell logs from signed-in users (M3), under §5.7.1, with consent;
  - HMWSSB tanker-spike proxy labels, only after that dataset is verified, tagged `proxy` and never mixed into headline metrics;
  - **simulated labels** (§5.7.7) only for the clearly labelled L2 pipeline demo, never mixed with real or proxy labels and never presented as real-world accuracy.
- **Start condition (proposal):** ≥ 30 failure episodes and ≥ 30 non-failure 90-day well-periods, from ≥ 3 areas. Until then the Report Card shows "Borewell model: collecting data (n/30)".
- **Features:** L1 margins, seasonal depth percentile, observed and forecast decline, well depth and age, pumping hours, exploitation category.
- **Validation:** leave-one-area-out cross-validation; isotonic calibration on held-out folds; Brier and PR-AUC against the L1 rule as baseline. Shown only if it beats L1.

#### 5.7.7 Borewell failure simulator (user request, 2026-11-28) · M2B

**Purpose:** demonstrate and test the L2 pipeline (labels → XGBoost classifier → calibration → Report Card) before real failure logs exist. It is **not** evidence of real-world accuracy: a model trained on simulated logs learns the simulator's own rules, and the Report Card says so.

**Method (`ml/hydropulse_ml/simulate.py`, fixed seed, deterministic):**
1. **Real inputs:** daily median series of qualified pilot stations (M1A/M2-01).
2. **Synthetic wells** per station (default 200): pump depth, drilled depth, 1–4 water-struck depths, station-to-well offset, pumping drawdown, minimum daily need and pumping hours. All are drawn from documented ranges (proposal), replaced by CGWB exploratory-well statistics if BW-R1 makes them available. Every range is listed in the simulator config and on the Report Card.
3. **Daily simulation:** pumping level = D(t) + offset + drawdown (+ noise). Yield falls stepwise as the level passes each water-struck depth. The well is dry when the level reaches pump depth minus submergence, or passes the deepest fracture.
4. **Events** follow the §5.7.1 definition exactly (dry ≥ 3 days; yield below need ≥ 7 days), written in the `borewell_events` shape with `label_source = 'simulated'`.

**Guardrails (tested, T-SIM):**
- output lives only in `ml/artifacts/simulated/` and is never written to user tables;
- every model trained on it has `training_label_source = 'simulated'`;
- every metric shown is labelled "Simulation self-consistency, not real-world accuracy";
- the UI shows a "Simulated" badge on any simulated example;
- real or proxy L2 training refuses any simulated rows (assertion).

**Demo value:**
- shows the full L2 workflow (training, leave-one-area-out validation, calibration, feature contributions);
- shows how many real logs are needed before switching ("collecting real data n/30");
- gives realistic example histories for the M3 failure-log UI.

#### 5.7.6 L3 Survival model · roadmap only

Cox or Weibull time-to-failure modelling (research.md §5.3) needs borewell age and dated failures for many wells. Not built until L2's data exists. Would require approving a survival library.

### 5.8 Action Planner (recommendation engine)

A rule-based engine that turns the evidence into the brief's actions. It isn't ML, because there is no outcome data on which actions work.

| Scope | Evaluated by | Stored | Shown |
| --- | --- | --- | --- |
| **Area** (community and water-board actions) | Pipeline, `backend/pipeline/actions.py`, at publication | `issued_actions` (append-only) with catalog version, so History shows the plan as it was | Details "What to do"; ranked list (water-board actions) |
| **Society** | Browser (TypeScript), from area facts + local profile + L1 result | Not stored (privacy) | Details "For your society", labelled "based on what you entered" |

**Catalog:** `backend/config/action_catalog.v1.json`, loaded by the pipeline into `action_catalog` (public; each version immutable). Each action has:
- id, scope and audience;
- title and plain-language steps;
- a reason template and timing (season);
- an effort band and a proportionality tier;
- conditions and exclusions over named facts;
- **source citations** (title, publisher, year, URL) with a verification status.

**Facts:**
- **Area:** status, trigger, severity, evidence band, seasonal depth percentile, L0 level, season (pre-monsoon Feb–May, monsoon Jun–Sep, post-monsoon Oct–Jan), exploitation category, station depth to water.
- **Society:** L1 band and margins, roof area, open land, existing rainwater harvesting or pit, STP present, tanker use, number of borewells.

**Catalog v1 (initial):**

| ID | Action | Audience | Fires when (summary, proposal) | Never when |
| --- | --- | --- | --- | --- |
| A01 | Log borewell output weekly (time to fill the sump, or litres per hour) | community | Any Watch, L0 ≥ Elevated, or L1 not Low | — |
| A02 | **Staggered pumping**: shorter sessions with rest periods; neighbouring borewells take turns | community | L0 ≥ Elevated, or L1 Elevated/High | — |
| A03 | Cut non-essential use; fix leaks; stagger supply timings | community | Watch severity ≥ 2, or L1 High | Evidence Low |
| A04 | **Shift to supplied or recycled water** for non-drinking uses: water-board treated-water tankers; own STP water for flushing and gardens | community | L0 High, L1 High, or exploitation critical/over-exploited with a Watch | Evidence Low |
| A05 | Plan tanker supply early for the coming weeks | community (society scope) | L1 High with evidence Medium/High | Evidence Low |
| A06 | **Rooftop rainwater harvesting** (store or recharge), with a volume estimate | community | Always offered as a no-regret step; priority higher if L0 ≥ Elevated; timing: prepare Feb–May, collect Jun–Oct | — |
| A07 | **Recharge pit or recharge well** | community | Station depth to water ≥ 5 m (proposal); for a society, also open land available | Station depth to water < 3 m (waterlogging risk) |
| A08 | Desilt and repair existing harvesting and recharge structures before the monsoon | community (society scope) | Has a structure, and the month is Mar–May | — |
| A09 | Verify the signal: compare with your own borewell readings | community | Evidence Low or "Needs verification" | — |
| A10 | Before deepening or drilling a new borewell, get a hydrogeological survey and check permission rules | community (society scope) | L1 High | — |
| B01 | Prioritise field inspection of borewell yields in this area | water board | Watch with evidence ≥ Medium | — |
| B02 | Prioritise tanker allocation planning | water board | L0 High with evidence ≥ Medium | Evidence Low |
| B03 | Rainwater-harvesting compliance and recharge-structure drive | water board | L0 ≥ Elevated, or exploitation critical/over-exploited | — |
| B04 | Check station sensor and maintenance | water board | Evidence Low, many flagged readings, or near-zero-persistence flag | — |

**Proportionality (hard rules, each a test):**
- Low evidence → only A01, A06 and A09, plus B04 for the water board.
- Supply-change and tanker actions (A04, A05, B02) need evidence ≥ Medium.
- A07 never fires when the station water table is shallow.
- No action promises an outcome.
- Every action states it is general guidance, not an engineering survey.

**Ranking:** the most severe triggering condition first, then proportionality tier (verify → no-regret → operational → supply change), then catalog order. At most 3 shown, plus "More steps". The top area action becomes the headline `action_text`.

**Rainwater-harvesting volume (A06):** V (kL/year) = roof area (m²) × normal annual rainfall (m) × runoff coefficient × collection efficiency. Normal rainfall and the coefficients must come from sources verified in REC-02. Until then, the formula and inputs are shown **without** a number.

**Source verification levels** ([ActionSources.md](ActionSources.md)):
- `primary`: read in the official document;
- `reported`: a dated news report of an official order, shown as "Reported by <outlet>, <date>";
- `unverified`: shown as "General guidance", with no numeric parameter.

REC-01 pass 1 (2026-11-28) found:
- **reported:** green-water tankers (A04), the RWH mandate for larger premises (A06, B03), and borewell permission rules (A10);
- **unverified:** the CGWB manual content (A06 coefficients, A07, A08), staggered pumping (A02), and normal rainfall (A06 volume hidden).

**Sources to cite:**
- CGWB *Manual on Artificial Recharge of Ground Water*;
- CGWB *Master Plan for Artificial Recharge to Groundwater in India* (2020);
- GHMC/HMWSSB rainwater-harvesting requirements;
- Telangana WALTA Act 2002 and its rules;
- the HMWSSB treated-water tanker service (organizer's article);
- the IMD normal annual rainfall for Hyderabad.

**Validation:**
- shared test vectors (facts → expected action IDs and order) for every rule and proportionality constraint;
- a citation check (no action shown without a source or the "general guidance" label);
- an optional domain-review checklist, recorded in the tracker.

## 6. Frontend (`frontend/`)

- **Routes:** `/` (Map; `?view=list`, `?area=<id>`, `?layer=`), `/history?area=<id>&from=&to=`, `/report`, and in M3 `/saved`.
- **URL state:** the URL is the source of truth for tab, view, area, layer and filters. Closing a panel keeps map position; the back button works.
- **Navigation:** three tabs in M1–M2 (Map, History, Report Card); Saved Areas is added in M3. The Action Planner ("What to do", M2) and the Borewell check (M2B) live **inside area details**, not in new tabs.
- **Borewell check (M2B):** the L1 computation (§5.7.4) and society-scope rules (§5.8) run in TypeScript in the browser, using published `error_quantiles` and `action_catalog`. The profile stays in localStorage until M3. A test asserts no request carries profile fields.
- **Public reads:** `v_current_status`, `v_issued_history`, `daily_levels`, `readings` (pilot stations only), `v_report_card`, `v_unverified_stations`, `v_public_snapshots`, `exploitation_units`, `public_refresh_status`.
- **M3 reads and writes:** `saved_areas`, `profiles`, `v_my_alert_status`.
- **Outlook display:** the t0 daily median and the day-14 endpoint with its interval. No line through intermediate days. Expired outlooks are not shown as active (§5.3.5).
- **Two different "latest" values:** "Latest reading: 74.62 m at 18:00, 27 Nov" (individual six-hourly value) is shown separately from "Daily median used by the model: 74.55 m (27 Nov)". Values illustrative.
- **Freshness, shown separately:** latest measurement (live), the input measurement of the issued warning, last successful import, last attempted refresh. Rollback banner per §5.3.5.
- **Offline-safe demo:** the pipeline's `--local-only` JSON export (`frontend/public/demo/snapshot.json`) is bundled and labelled "Historical example from <date>". It is used only when Supabase is unreachable.
- **Env:** `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`, `VITE_MAPTILER_KEY` in `frontend/.env.local`.

## 7. Database

Full design in [Schema.md](Schema.md). Migrations in `db/migrations/NNNN_name.sql`, applied through the pooler. Scripts in `db/scripts/`.

## 8. API contract

| Consumer | Interface | Operations |
| --- | --- | --- |
| Browser (anon) | PostgREST `GET` | The public reads listed in §6 |
| Browser (signed in, M3) | PostgREST | Own `saved_areas` (select, insert, delete); own `profiles` (select, update opt-in and consent); `v_my_alert_status` (select) |
| Browser (M3) | Supabase Auth | `signInWithOtp({ phone })`, `verifyOtp`, `signOut`; account deletion request via `request_account_deletion()` RPC |
| Pipeline | psycopg via pooler | All writes, in transactions |
| Pipeline (M3) | Twilio REST | WhatsApp sandbox |
| Pipeline | NWDP CKAN | `package_show`, resource download |

## 9. Authentication and authorization

- **Sign-in (M3):** phone OTP only (`+91`). On the Twilio trial, only verified caller IDs receive codes; Supabase test numbers cover the demo.
- **RLS** on every table. Public tables: `SELECT` only, with **column-level grants** that leave out internal fields (`artifact_path`, `local_path`, error text).
- **Pipeline-only tables** (`source_snapshots`, `ingestion_runs`, `run_snapshots`, `station_aliases`) get no client grants. Public run status comes from `public_refresh_status`, a sanitized table the pipeline writes. Public provenance comes from `v_public_snapshots` (resource, MD5, dates; no file paths).
- **Owner alert status (R05, M3):** `authenticated` gets `SELECT` on **only** the columns `id`, `user_id`, `warning_id`, `channel`, `status`, `updated_at` of `alert_deliveries`. An RLS policy `using (user_id = auth.uid())` restricts rows. `provider_message_id`, `error_code` and `attempts` have no client grant. `v_my_alert_status` is a `security_invoker` view selecting only granted columns, joined with public `issued_warnings` and `areas`, so its underlying permissions exist. This is an **M3 acceptance requirement** (T-AUTH-2a) and doesn't block M1A–M2.
- **Testing:** every public view and table is tested as `anon`; in M3, as two different signed-in users as well (T-AUTH-1, T-AUTH-2a).

## 10. Security

- **C01 / R01:** the Supabase database password and secret key were shared in chat. **The user authorizes their continued use without rotation and accepts the risk (latest decision, 2026-11-29; it supersedes the earlier requirement).** Rotation gates nothing. All other rules in this section stay, and applying a live migration needs explicit authorization.
- Secrets live only in Git-ignored `.env` files (checked with `git check-ignore`). The build output is scanned for `sb_secret` before any release.
- Phone numbers are read only by the pipeline for sending, never logged (masked as `+91******1234`), and never copied out of `auth.users`.
- The MapTiler key is restricted to localhost origins.
- No secrets, paths or raw errors are exposed through public tables or views.

## 11. Scalability and performance

- **Storage (estimate, to be measured in M1C-01 and M2-03):** pilot raw readings of roughly 1 M rows, plausibly 100–200 MB with indexes. The free tier allows 500 MB. If measurement shows pressure, raw readings are kept only for pilot stations. All-state storage is a configuration change if space allows.
- First load fetches only `v_current_status` (≈ 134 rows). History loads per area and range.
- Indexes per Schema. Status reads use the current publication only. Staleness is a cheap expression.
- The pooler is in Singapore (`ap-southeast-1`), about 60–80 ms from Hyderabad. Acceptable.

## 12. Deployment (local)

1. `python -m venv .venv`; install `backend/requirements.txt` and `ml/requirements.txt`.
2. Apply `db/migrations` via the pooler URL.
3. Initial import: `python -m backend.pipeline.run --force --trigger initial`.
4. Frontend: `npm ci && npm run build && npm run preview` (or `npm run dev`).
5. Schedule: Windows Task Scheduler, **weekly Monday 06:00 IST**, running `backend/scripts/run_pipeline.ps1` (decided).

### 12.1 Rollback semantics (C06)

- **Measurements** (`readings`, `daily_levels`) are not versioned. They always hold the latest imported values; each reading records the snapshot that supplied it.
- **Derived outputs** (`issued_outlooks`, `issued_warnings`) are versioned by publication. Each issued record stores the exact inputs it used: measurement timestamp, baseline day and depth, latest depth, observed and forecast values, snapshots via the publication link.
- **Derived-output rollback** (e.g. a model bug): `db/scripts/rollback_publication.sql` switches `is_current` to an earlier publication and writes a `note`. The UI shows that publication's stored inputs, labelled "Issued <date> from measurements up to <date>", with the rollback banner. Read-time rules (§5.3.5) mean an old publication's forecast shows as **expired** and its warning as **Insufficient data** once its inputs are older than 7 days, even though the station has newer readings. Rollback never triggers alerts.
- **Bad raw import** (e.g. a corrupted file passed the gates): run `--from-snapshot <good_id>` under the lock. For each reading whose `snapshot_id` is the bad snapshot:
  - if the good snapshot contains that station and timestamp, restore its value and flag;
  - if the reading exists **only** in the bad snapshot, delete it. Readings are measurements, not issued history.
  
  Then recompute the affected `daily_levels`, mark the bad snapshot `validation_status = 'invalid'` (with a note), and create a new normal publication. Issued history is never deleted.
- **Code rollback** needs an authorized baseline commit (task G-01).

## 13. Monitoring

- `ingestion_runs`: status, counts by rule, gate results, sanitized error.
- `public_refresh_status`: last attempt, last success, last source change, latest measurement per resource.
- Logs in `backend/logs/` (Git-ignored), with masked phone numbers.

## 14. Testing

| Level | Coverage |
| --- | --- |
| Unit (pytest) | Station identity normalization; sign flip; hard-invalid vs suspect rules; duplicate handling; daily median; baseline ±2 days with same-duration reference; observed completeness; percentile with ties and year-wrap; every row of the §5.3.4 decision table; minimum decline; small-sample severity cap; evidence formulas, rounding and band edges (49.5 → 50 Medium, 74.4 → 74 Medium, 74.5 → 75 High); deterministic ranking ties; gate including near-zero persistence; implausible output; warning-evaluation outcome classification |
| Leakage and boundaries (R04) | At every cutoff: max training target day ≤ cutoff; features, flags, missing-value handling and seasonal references use no data after the cutoff. No development target day > 2025-03-31; no calibration target day > 2025-12-31 or < 2025-04-01 cutoff; boundary-crossing cutoffs purged. Hyperparameter selection reads only development results; interval code reads only calibration errors; gate reads only evaluation errors. |
| Reproducibility (R03) | Same inputs + seed → same model ID and metrics; two single-station models on the same files → different IDs |
| Local-only (R01) | `--local-only` makes no network or database connection (socket guard in tests) |
| Raw-data protection (T-RAW-RO, mandatory at M1A) | MD5, size and modification time of every original file under `HYDROPULSE_RAW_DIR` are unchanged after the full local run; a write guard (audit hook on write-mode `open`, rename, replace, remove, mkdir and rmdir) fails on any write inside the raw directory; outputs only under `ml/artifacts/` |
| Pipeline integration (R07) | Unchanged fingerprint → processing skipped, freshness refreshed; same MD5 after a failed validation, processing or publication → reprocessed; changed cleaning/feature/model/pilot config → reprocessed; failed fetch and failed quality gate keep the publication; idempotent rerun; revised reading recomputes the day; non-blocking lock exits with code 3; crash after publish commit → run recovered as succeeded, no duplicate publication; abandoned run handling; raw-import rollback deletes bad-only readings |
| Validity and rollback (R06) | Rollback to a publication whose inputs are > 7 days old → effective `insufficient_data`, outlook `expired`, rollback banner shown, no alerts; station with newer readings → "newer readings" note; expired `target_day` → outlook not active |
| DB / RLS (T-AUTH) | M1C: `anon` reads every public object and can't read internal tables or columns (`local_path`, `artifact_path`, errors); exactly-one-current trigger. M3 (R05): user A sees only own alert status columns; `provider_message_id` and `error_code` unreadable; user A can't read or modify B's rows |
| Frontend | Status labels for all decision-table rows; stale, expired and rollback overrides; panel and sheet focus behaviour; list ranking |
| Action Planner (T-ACT) | Shared test vectors run against **both** the Python and TypeScript evaluators; every proportionality rule; every displayed action has a verified source or the "general guidance" label; issued plan reproduced from stored facts + catalog version |
| Simulator (T-SIM) | Deterministic with a seed; events match the §5.7.1 definition; output only under `ml/artifacts/simulated/`; real or proxy L2 training rejects simulated rows; every simulated metric carries the self-consistency label |
| Borewell (T-BW) | L0 levels per condition; L1 offset matching (±3 days), unknown drawdown, missing inputs → Not assessable, no-offset → station-level only, probability from quantiles, what-if cap, risk-band edges; exceedance-probability reliability report; no network request carries profile fields |
| End to end | M1C: Bachupally → map → details → history → Report Card. M3: OTP with a Supabase test number (UI flow) **and separately** live SMS to a verified number (delivery); save; WhatsApp to a joined number |

## 15. Interface contracts registry (dual-agent workflow, approved by the user 2026-11-28; amended 2026-11-29)

Claude and Codex communicate through these contracts, not through assumptions about each other's code. Each points to its authoritative section; this registry adds no new specification.

- **Status:** `draft` until both agents agree it and the user approves it; then `agreed vN`. Agreeing a contract is not a review of the other agent's implementation.
- **Agreement:** each contract must be `agreed` before the first task that depends on it starts (ImplementationPlan task CT-xx).
- **Changes:** follow AgentRules §6.4.

| ID | Contract | Authoritative source | Producer (owner) | Consumer | Needed by | Status |
| --- | --- | --- | --- | --- | --- | --- |
| CT-01 | **Publication tables and transaction**: tables, columns, types, nullability, keys, constraints; (observation and ingestion tables: CT-10); what the pipeline writes in one transaction; the exactly-one-current rule; processing fingerprint; error handling | Schema §3, §7; TRD §4, §12.1 | Codex (DDL) + Claude (publication semantics) | each other | M1C-01, M1C-02 | **agreed v1** (both agents; user confirmed 2026-11-29): measured publication and replay, §15.3–15.4 |
| CT-10 | **Observation and ingestion tables** (split from CT-01): stations, aliases, areas, source snapshots, ingestion runs, run snapshots, readings, daily levels, public refresh status; types, nullability, keys, quality flags, private columns | Schema §3.1–3.8, §4–5; TRD §4, §5.1 | Codex (DDL) + Claude (ingestion semantics) | each other | DB-02 | **agreed v1** (both agents; user confirmed 2026-11-29): `6f42cab` + §15.3–15.4; S5 omitted |
| CT-02 | **Public read model**: `v_current_status`, `v_issued_history`, `v_report_card`, `v_public_snapshots`, `public_refresh_status`, `daily_levels`, `readings`; fields, units (m below ground, IST dates), effective/stale/expired/rollback fields, grants | Schema §4–5; TRD §5.3.5, §6 | Codex | Claude | M1C-03…06 | **agreed v1** (both agents, 2026-11-29): §15.5, `1e9c6e9`; user asked for finalization |
| CT-03 | **Status vocabulary and evidence**: status, trigger, `observed_state`/`forecast_state`, severity bands and cap, evidence formulas, rounding, bands, ranking order, display wording | TRD §5.3–5.4; Design §2 | Claude | Codex | M1B-05, M1C-04 | **agreed v1** (user approved 2026-11-29; Codex consumer agreement 2026-11-29) |
| CT-04 | **Offline JSON snapshot**: file name, top-level shape mirroring CT-02 rows, `generated_at`, `is_historical_example: true`, schema version | TRD §6 (to be specified before M1C-07a) | Claude | Codex | M1C-07a/b | **agreed v1** (both agents, 2026-11-29): `offline-1` per §15.5; production release not authorized |
| CT-05 | **Model publication fields**: `error_quantiles` (P05…P95 + n) and `exceedance_reliability` JSON shapes; `model_versions` public columns; outcome reasons | Schema §3.9–3.10; TRD §5.2, §5.7.4 | Claude | Codex | M1C-06, M2B-01, M2B-03 | **agreed v1** (both agents; user confirmed 2026-11-29): §15.1, §15.2 A–E; probability computation is M2B |
| CT-06 | **Borewell L1 math**: inputs, units, offset matching, Dc/Dy, margins, probability from quantiles, what-if cap, risk bands, unavailable states, caveats; plus reference test vectors (`ml/` produces, Codex consumes read-only) | TRD §5.7.1–5.7.4 | Claude | Codex (TS implementer) | M2B-03, M3-07 | draft; producer proposal 2026-11-29 ([BorewellContract](BorewellContract.md)), awaiting Codex and user |
| CT-07 | **Action catalog and evaluators**: catalog JSON schema and version ids, fact names and threshold semantics, tie-breaking and ranking, proportionality rules; shared vectors at `backend/config/action_vectors.<version>.json` (Codex's TS tests read them read-only) | TRD §5.8; Schema §3.17–3.18 | Claude | Codex | M2-11a, M2-11b, M2-12, M2B-04 | draft; producer proposal 2026-11-29 ([ActionPlannerContract](ActionPlannerContract.md)), awaiting Codex and user |
| CT-08 | **Exploitation layer data**: `exploitation_units` fields, geometry format, edition year, licence note | Schema §3.14 | Codex (table) + Claude (ingested values) | each other | M2-06a/b | draft; producer proposal 2026-11-29 ([ExploitationData](ExploitationData.md)), awaiting Codex and user |
| CT-09 | **Alerts and personalization (M3)**: `alert_deliveries` columns and states, `v_my_alert_status`, `profiles` consent fields, `borewell_profiles`/`borewell_events`, deletion request | Schema §3.16, §3.19; TRD §5.6, §9 | Codex (DDL) + Claude (writer) | each other | M3-01, M3-04a, M3-04b, M3-06 | draft; producer proposal 2026-11-29 ([M3Foundations](M3Foundations.md)), awaiting Codex and user |

### 15.1 CT-03 and CT-05 items (proposed 2026-11-29; **approved by the user 2026-11-29**)

From the M1B implementation. TRD §5.3–5.4 and Schema §3.9–3.13 stay authoritative; these add what those sections leave open.

- **CT-03:** approved by the user (all six items). Short map labels (Design §2, for example “Watch · High” and “Needs verification”) stay **alongside** the full labels of item 2. **Agreed v1** on 2026-11-29 (Codex consumer reply).
- **CT-05:** the six items are approved. **The contract stays incomplete** until §15.2 is approved and agreed.
- Consistency check (2026-11-29): items 4–6 match the severity bands and small-sample cap (§5.3.3), the formulas, rounding and bands (§5.4) and the ranking order (§5.4). Item 5 adds only the no-Watch case. Schema §3.13 requires `severity_band` iff Watch, which item 4 satisfies.
- Agreement on a contract is not a review of either agent's implementation.

**CT-03 (status and evidence)**

| # | Proposal |
| --- | --- |
| 1 | `status` is one of `watch`, `no_unusual_decline`, `insufficient_data`; `trigger` (`observed`, `forecast`, `both`) only for `watch`; `observed_state` and `forecast_state` are `unusual`, `normal` or `unavailable` |
| 2 | Display labels (exact strings): "Watch: observed and forecast decline"; "Watch: observed decline"; "Watch: forecast decline"; "No unusual decline detected (measured or forecast)"; "No unusual measured decline · Outlook unavailable"; "No unusual decline in the forecast · Measured evidence unavailable"; "Insufficient data", or "Insufficient data: no new readings since YYYY-MM-DD" when stale. Schema §3.13 has no label column, so the frontend derives them from status, trigger, states and `measurement_day` |
| 3 | Changes in metres below ground; positive means the water level fell |
| 4 | `severity_band` 1–3 only for `watch`; `severity_capped` marks the small-sample cap |
| 5 | Headline evidence for a Watch: the severity-setting trigger's score (the higher score if both share the band). **Without a Watch** (not defined in §5.4): the observed score, else the forecast score, else null; `evidence_band` follows it |
| 6 | Evidence scores are integers 0–100, rounded half up; null when that trigger is unavailable |

**CT-05 (model publication fields)**

| # | Proposal |
| --- | --- |
| 1 | Gate failed: `outcome = 'failed'` with `outcome_reason`; `issued_outlooks.available = false` with `unavailable_reason`; predicted change, depth and interval null; `model_version_id` still set because a model was trained |
| 2 | `outcome` comes from the unrounded ratio. `numeric(6,3)` could show a failing 0.9504 as 0.950, so consumers must not recompute pass or fail |
| 3 | No interval: `interval_lo_m`, `interval_hi_m`, `interval_coverage_eval` null; `n_calibration_errors` filled |
| 4 | Gate failed: `error_quantiles` null |
| 5 | `mae_last_year_m` covers only cutoffs where last year exists (42 of 44 for Bachupally), so it isn't comparable with `mae_xgb_m`. Put the same-subset XGBoost and persistence MAE and the subset size in `model_versions.backtest_summary` (no DDL change) |
| 6 | `warning_eval` keys: `hit`, `false_alarm`, `miss`, `correct_quiet`, `forecast_unavailable`, `events_without_forecast`, per-event `lead_days`; precision and recall null when undefined |

### 15.2 CT-05 completion (Claude, 2026-11-29; progression and the 30-error minimum **approved**, R-6; **not agreed until Codex agrees**)

**A. `error_quantiles`** (as implemented in `ml/hydropulse_ml/intervals.py`)

```json
{"n": 34, "quantiles": {"P05": -0.81, "P10": -0.55, "...": 0, "P95": 0.72}}
```

| Rule | Value |
| --- | --- |
| Numbers shown | Illustrative only |
| Error | actual day-14 change − predicted change, metres. Positive: the water ended deeper than predicted. Matches §5.7.4: depth = predicted depth + e |
| Source | Calibration-period errors only |
| Keys | All 19: `P05`, `P10` … `P95`; linear-interpolation quantiles; non-decreasing |
| Null | Gate not passed, or `n` < 30 (O1, approved; enforced in `ml/hydropulse_ml/intervals.py`) |
| Consumer | Null means no probability is shown. Never rebuild quantiles from other fields |

**B. `exceedance_reliability`** (station-level, evaluation period; §5.7.4)

```json
{"version": "exceed-v1", "horizon_days": 14, "n_cutoffs": 44,
 "thresholds": [{"deeper_by_m": 0.25, "n": 44, "events": 6, "brier": 0.11, "brier_base_rate": 0.12,
   "bins": [{"lo": 0.0, "hi": 0.2, "n": 31, "mean_predicted": 0.06, "observed_frequency": 0.10}]}]}
```

| Field or rule | Definition (numbers above are illustrative; arrays are shortened) |
| --- | --- |
| Event | realised day-14 depth ≥ depth at the cutoff + `deeper_by_m` |
| Predicted probability | share of calibration errors e with (predicted change + e) ≥ `deeper_by_m` |
| Base rate | at each cutoff, share of prior-year same-season 14-day changes (§5.3.2) ≥ `deeper_by_m`; cutoffs without an eligible reference are left out of both scores |
| `thresholds` | exactly 0.25, 0.5, 1.0, 1.5 and 2.0 m, in that order |
| `bins` | five, [0, 0.2), [0.2, 0.4), [0.4, 0.6), [0.6, 0.8), [0.8, 1.0]; an empty bin has `n` 0 and null means |
| `brier`, `brier_base_rate` | mean squared difference between probability and outcome (0 or 1), on the same `n` cutoffs; 3 decimals |
| Null (whole field) | gate not passed, `error_quantiles` null, or fewer than 30 scorable evaluation cutoffs |
| Visibility | public, like the rest of `station_model_evaluations` |
| Consumer | null means “not available”. No new probability may be computed from this field; it reports past reliability only |

The producer writes `null` today (no model passed). Computing it is M2B work.

**C. `model_versions` visibility** (matches Schema §4–5)

| Public | Private |
| --- | --- |
| `id`, `algorithm`, `purpose`, `training_label_source`, `scope`, `station_id`, `training_subset_fingerprint`, the three config versions, `params`, `seed`, `training_cutoff`, `code_version`, `periods`, `backtest_summary`, `created_at` | `artifact_path` |

`backtest_summary` is public, so it holds no paths, host names or free-text errors. Proposed keys, each nullable: `cutoffs`, `scored_cutoffs`, `non_overlapping_windows`, `mae_xgb_m`, `mae_persistence_m`, `ratio`, `ratio_interval` ([low, high]), `bias_xgb_m`, `last_year_subset` {`cutoffs`, `mae_last_year_m`, `mae_xgb_m`, `mae_persistence_m`}.

**D. Forecast nullability and publication**

| Case | `outcome` | `model_version_id` (evaluation / outlook) | `available` | Predicted values | Interval | `error_quantiles` |
| --- | --- | --- | --- | --- | --- | --- |
| Released model, interval supported | passed | set / set | true | set | set | set |
| Released model, no interval | passed | set / set | true | set | null | per O1 |
| Released model, missing input or implausible output | passed | set / set | false + reason | null | null | set |
| Gate passed but **not released** by the user | passed | set / set | false, “No released operational model” | null | null | null |
| Gate failed | failed | set / set | false + gate reason | null | null | null |
| Training unavailable | training_unavailable | null / null | false + reason | null | null | null |
| No model considered for the station | **no evaluation row** | — / null | false, “No released operational model” | null | — | — |

- An outlook is available only for a model the user has released for operation (DR-6). Experimental and retrospective research forecasts are **never** written to publication tables.
- `unavailable_reason` and `outcome_reason` are display text, not codes. Consumers branch on `available` and `outcome` only.

`station_model_evaluations` nullability: `station_id`, `outcome`, `outcome_reason`, `evaluation_reused` and `label` are never null. `model_version_id` is null only for `training_unavailable`. Every metric is nullable. `interval_lo_m`, `interval_hi_m`, `interval_coverage_eval`, `error_quantiles` and `exceedance_reliability` are null unless the outcome is `passed`. All columns are public. `warning_eval.lead_days` is a list with one entry (integer or null) per event.

**E. Consumer semantics**

| Situation | Frontend shows |
| --- | --- |
| `available = false` | “Outlook unavailable” with the reason; no number, line or interval |
| `available = true`, interval null | The day-14 endpoint without a range |
| Outlook expired (§5.3.5) | “Outlook expired”, never as current |
| `outcome = failed` | Report Card row “failed” with reason and metrics; no accuracy claim |
| Null metric | “not available”, never 0 |

**To agree with Codex:** A–E. O1 and O2 are closed by A and B.

### 15.3 Measured-data publication minimum: CT-01, CT-10, CT-02, CT-04 (Claude, 2026-11-29; proposed here, **agreement state in the registry above and in §15.5**)

Schema §3–5 and §7 stay authoritative for tables, columns and grants. These items add what is needed to load a measured-only publication, and name the places where Schema needs a change. A working local producer exists (`python -m backend.pipeline.run --local-only`, payload `publication-draft-1`); it may change until agreement.

**Producer facts (CT-01, CT-10)**

| # | Item |
| --- | --- |
| 1 | Station and area ids per Schema §3.1 and §3.3. Payload rows refer to each other by natural keys: station id; snapshot (`resource_id`, `md5`); model version id; publication `processing_fingerprint`. The loader assigns identity columns (`publications.id`, `run_id`, `snapshot_id`, and `outlook_id` from the same publication and station) |
| 2 | ISO 8601 times with offset. Source times are read as IST (unproven). Days are IST dates. The portal's `source_last_modified` states no zone (UTC assumed) |
| 3 | Depth in metres below ground, 3 decimals; positive change means the water fell. Percentiles 1 decimal |
| 4 | Stations of the three pilot districts: 147; 146 are `is_pilot`, and the one excluded by decision D6 stays as a station with `is_pilot` false and no area. Readings and daily levels only for `is_pilot` stations |
| 5 | One warning and one outlook per area in each publication. Every outlook is unavailable. Evaluation, model version and model snapshot rows only for the one evaluated station |
| 6 | Source coordinates are copied to the display columns; `coord_status` is `conflict` (shared position) or `unverified`. None is `plausible` or `confirmed` |
| 7 | `processing_fingerprint` covers sources, cleaning, feature and model config versions, pipeline settings, station notes, the evaluation, and the warning-rule and payload versions. A forced run with an already published fingerprint checks but does **not** publish again (reconciles TRD §4 `--force` with Schema §3.11 uniqueness) |
| 8 | One publication's rows (Schema §3.4–3.13) and the `is_current` switch commit together; readings upsert, newer snapshot wins; `daily_levels` recomputed for affected station-days. A failed or gate-failed run changes only the run row and `public_refresh_status` |
| 9 | Rollback switches `is_current` and sets `note`; it never creates a publication or an alert (§12.1) |
| 10 | Payload: `tables/<table>.json` (arrays), except `readings.csv` and `daily_levels.csv` (empty field means null); `manifest.json`; `SHA256SUMS`. `local_path` and `artifact_path` are private. Current size: about 471,000 readings, 119,000 daily rows, 62 MB |

**Schema changes needed (the database owner decides the DDL)**

| # | Finding | Proposal |
| --- | --- | --- |
| S1 | `v_current_status` lists only mapped areas. No station is `plausible` or `confirmed`, so the view would return **no rows** and no measured warning could be shown | One row per pilot area, with `coord_status`; latitude and longitude **null** unless `plausible` or `confirmed`. Lists and details show every row; the map marks only rows with coordinates |
| S2 | Stations without any valid reading | Allow null `measured_at`, `measurement_day`, `latest_depth_m` on warnings and outlooks, and null `target_day` |
| S3 | `l0_stress` is M2 work | Allow null; consumers show nothing |
| S4 | Unavailable triggers | `*_change_m`, `*_percentile`, `*_reference_n`, `*_reference_years` null |
| S5 | Optional | `public_refresh_status.newer_version_published` boolean (the producer knows when a newer file is published but not held) |

**Public read model (CT-02)**

| # | Item |
| --- | --- |
| 1 | Computed fields and effective status follow §5.3.5 with IST calendar days. Shared vectors: `backend/config/readtime_vectors.v1.json` (Claude worktree, 9 cases); the database view should give the same results |
| 2 | `effective_status` replaces the issued status on screen; severity and evidence are labelled “at issue”; a row that is effectively `insufficient_data` isn't ranked by severity |
| 3 | Ranking per §5.4. Headline evidence is derived (CT-03 item 5); it isn't a column |
| 4 | Forecast: branch on `outlook.available` and `outlook_active` only; show `unavailable_reason` as text |
| 5 | Show separately: live `last_measured_at`, the input `measured_at`, `last_success_at`, `last_attempt_at` |
| 6 | Report Card: `v_report_card` returns only evaluated stations (today one, `failed`). Never show a missing metric as 0 or recompute pass or fail |

**Offline snapshot (CT-04; shape for agreement, not implemented)**

| Item | Proposal |
| --- | --- |
| File | `snapshot.json` for `frontend/public/demo/`, written by the pipeline; Claude hands over its path and never writes into `frontend/` |
| Identifiers and nulls (Codex, accepted) | database `bigint` identifiers as decimal strings; ISO 8601 times with zone; explicit nulls; unknown `schema_version` rejected; one publication per file, with provenance |
| Top level | `schema_version` (`offline-1`), `generated_at`, `is_historical_example` (always true), `publication` {`published_at`, `note`}, `current_status` (rows shaped like `v_current_status` without the computed time fields), `daily_levels` {station id: [[day, depth_m, n_readings]]}, `report_card`, `snapshots` (as `v_public_snapshots`), `refresh_status` |
| History range | the 400 days up to the newest measurement, for every pilot area |
| Excluded | private columns, six-hourly readings, local paths |
| Consumer | recompute stale and expired states at read time; label “Historical example from <date>” |

**To settle with Codex:** the view column names for the computed fields; whether S1–S5 fit the draft migrations; who writes the loader (proposed: Claude, in `backend/`, against the agreed DDL).

### 15.4 Producer replies to Codex's CT-10 and CT-01 questions (Claude, 2026-11-29)

Agreement on a contract also needs the user's approval. These replies describe what the local producer does.

| Question (`db/contracts/approval-choices.txt`, `CT-10-draft.txt`) | Producer reply |
| --- | --- |
| Writer guarantees | Confirmed: every stored reading names its source snapshot; `n_readings` ≥ 1 and `n_flagged` ≥ 0 are always set; stations without a valid reading have null first and last valid times; `started_at` always set, `finished_at` null while running; `counts` and `gate_results` null until computed; refresh timestamps and hashes null until their event |
| Snapshot precedence | Within a resource, the newer published version replaces the older. Across resources, files are ordered by their newest measurement (then resource id); the later one wins on the same station and time. The writer reprocesses under the ingestion lock |
| One difference to handle | The local payload is rebuilt from the held versions. A database upsert would keep a reading that a newer version dropped. Proposed: keep it (as Schema §3.7 implies) and count such readings in the run's `counts` |
| Initial aliases | One per station, `reason = 'initial'`, inserted in the same transaction as the station |
| Days with only invalid readings | No `daily_levels` row; an existing row is deleted |
| Paths and errors | `local_path` is private. Run errors have directory paths removed and are never public |
| Types | Source values with magnitude ≥ 1000 are rejected, so depths fit `numeric(8,3)`; suspect depths above 100 m are stored flagged |
| CT-10 | Producer **agrees the draft** as written. S5 (§15.3) is optional and not required for agreement |
| CT-01 forced identical replay | Run status `succeeded` with a note; the input is recomputed and checked; no new publication, no change of the current one, no alert. Matches Codex's recommendation |
| CT-02 unverified stations | Agrees with showing them in lists, history and Report Card without map geometry; S1 asks the same of `v_current_status` |

### 15.5 CT-02 projection and CT-04 typing (Claude, 2026-11-29; **agreed v1 by both agents**)

Codex accepted S1–S4 and omitted S5; those parts of §15.3 are agreed for measured data.

**CT-02 `v_current_status`: one row per pilot area**

| Group | Columns |
| --- | --- |
| Area and station | `area_id`, `area_name`, `station_id`, `display_name`, `district`, `coord_status`, `coord_source`, `coord_note`, `display_latitude`, `display_longitude` (both null unless `plausible` or `confirmed`), `quality_note`, `last_measured_at` (live) |
| Publication | `publication_id`, `published_at`, `publication_note` |
| Warning | every other `issued_warnings` data column of Schema §3.13 under its own name |
| Outlook | `outlook_available`, `outlook_unavailable_reason`, `target_day`, `predicted_change_m`, `predicted_depth_m`, `interval_lo_m`, `interval_hi_m`, `model_version_id` |
| Computed (§5.3.5) | `effective_status`, `station_stale`, `input_stale`, `outlook_active`, `has_newer_readings`, `is_rolled_back` |

`issued_at`, `measured_at` and `measurement_day` come from the warning. Consumers derive the wording of stale reasons. Ranking per §5.4 is applied by the query or consumer. The other views follow Schema §4.

**CT-04 typing (replaces the nested history shape of §15.3)**

| Item | Value |
| --- | --- |
| Top level | `schema_version` "offline-1", `generated_at`, `is_historical_example` true, `publication` (object), and the arrays `current_status`, `daily_levels`, `report_card`, `snapshots`, `refresh_status` |
| `publication` | `id` (decimal string), `processing_fingerprint`, `published_at`, `note` (nullable) |
| Rows | arrays of objects using CT-02 column names; `daily_levels` rows hold `station_id`, `day`, `median_depth_m`, `n_readings`, `n_flagged` |
| `current_status` | the view's columns without the six computed ones |
| Types | `bigint` ids as decimal strings; other numbers as JSON numbers; dates `YYYY-MM-DD`; times ISO 8601 with offset; absent values explicit `null` |
| History | the 400 days up to the newest measurement |
