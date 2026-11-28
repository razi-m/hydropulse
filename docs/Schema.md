# HydroPulse: Database Schema

| | |
| --- | --- |
| **Status** | **Approved: revision 4 (2026-11-28).** Post-approval amendments 4.1 are listed in [TRACKER.md](TRACKER.md). |
| **Date** | 2026-11-28 |
| **Database** | Supabase Postgres, schema `public` (plus Supabase-managed `auth`) |
| **Migrations** | `db/migrations/NNNN_<name>.sql`, applied in order via the Session pooler. M3 tables come in separate, later migrations. |

## 1. Conventions

- **Primary keys:** deterministic `text` IDs for stations and areas (§3.1); `bigint generated always as identity` for event rows; `uuid` for users.
- **Times:** `timestamptz` stored in UTC, with source times parsed as `Asia/Kolkata`. Calendar days are `date` in IST.
- **Depth:** `numeric(8,3)` metres below ground, positive = below. No range `CHECK`s: suspect values are kept and flagged (§6), so validation can change without a migration.
- **Audit fields:** `created_at`, `updated_at` (maintained by trigger) on mutable tables.
- **Issued records** (`issued_outlooks`, `issued_warnings`) are append-only. Triggers block `UPDATE`/`DELETE`; on `publications`, only `is_current` and `note` may change.
- **Enums** are `text` + `CHECK`.
- **No arrays for references.** Many-to-many links use junction tables with foreign keys.
- **No PostGIS in the MVP.** Coordinates are numeric; geometry is GeoJSON `jsonb`.

## 2. ER diagram

```mermaid
erDiagram
  stations ||--o{ station_aliases : "known as"
  stations ||--o{ readings : has
  stations ||--o{ daily_levels : has
  stations ||--|| areas : represents
  source_snapshots ||--o{ readings : "last supplied"
  ingestion_runs ||--o{ run_snapshots : uses
  source_snapshots ||--o{ run_snapshots : "used in"
  ingestion_runs ||--o| publications : produces
  publications ||--o{ publication_snapshots : "built from"
  source_snapshots ||--o{ publication_snapshots : "input to"
  model_versions ||--o{ model_version_snapshots : "trained on"
  source_snapshots ||--o{ model_version_snapshots : "training input"
  publications ||--o{ publication_models : uses
  model_versions ||--o{ publication_models : "used in"
  publications ||--o{ station_model_evaluations : records
  model_versions |o--o{ station_model_evaluations : "evaluated in"
  stations ||--o{ station_model_evaluations : "evaluated for"
  stations |o--o{ model_versions : "single-station model of"
  publications ||--o{ issued_outlooks : contains
  publications ||--o{ issued_warnings : contains
  stations ||--o{ issued_outlooks : for
  stations ||--o{ issued_warnings : for
  model_versions ||--o{ issued_outlooks : "made by"
  issued_outlooks |o--o{ issued_warnings : supports
  auth_users ||--|| profiles : has
  auth_users ||--o{ saved_areas : saves
  areas ||--o{ saved_areas : "saved as"
  issued_warnings ||--o{ alert_deliveries : triggers
  auth_users ||--o{ alert_deliveries : receives
  issued_warnings ||--o{ issued_actions : recommends
  action_catalog ||--o{ issued_actions : "defines"
  auth_users ||--o{ borewell_profiles : owns
  areas ||--o{ borewell_profiles : "nearest station area"
  borewell_profiles ||--o{ borewell_events : logs
```

Attribute lists are in §3. The diagram shows relationships only.

## 3. Tables

### 3.1 `stations`

**Canonical identity (the one algorithm used everywhere):**

```
source_key = upper(trim(district))
           + "|" + collapse_spaces(NFKC(repair_encoding(source_name))).trim()
           + "|" + format(latitude,  "%.4f")
           + "|" + format(longitude, "%.4f")
station_id = "st_" + lower(hex(sha1(utf8(source_key))))[0:12]
```

`repair_encoding` decodes cp1252 bytes that were mis-read as UTF-8 (e.g. `CafÃ©`/`Caf�` → `Café`). The ID is derived from the **source** coordinates and never changes. Corrected positions go in the display fields, and additional source keys for the same physical station go in `station_aliases`.

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `id` | text | PK, `~ '^st_[0-9a-f]{12}$'` |
| `source_key` | text | not null, unique |
| `source_name` | text | not null (after encoding repair) |
| `display_name` | text | not null |
| `district`, `district_lgd_code` | text | district not null |
| `source_latitude`, `source_longitude` | numeric(9,6) | not null |
| `display_latitude`, `display_longitude` | numeric(9,6) | not null, default = source values; corrected only from a cited source |
| `coord_status` | text | `in ('unverified','plausible','conflict','confirmed')` default `'unverified'`. `plausible` = in bounds and not shared, **not** independent confirmation; `confirmed` = ownership confirmed by a cited independent source (TRD §5.1). Mapped: `plausible`, `confirmed`. |
| `coord_source` | text | required when display coordinates differ from source coordinates (`CHECK`) |
| `coord_note` | text | e.g. "Shares source coordinates with Boiguda (Hyderabad) with a different series" |
| `is_pilot` | boolean | not null default false |
| `quality_note` | text | e.g. suspect sensor |
| `first_measured_at`, `last_measured_at` | timestamptz | from `ok` readings; **null when the station has no valid reading** (shown as Insufficient data, "No valid readings yet"; excluded from modelling) |
| `created_at`, `updated_at` | timestamptz | audit |

Index: (`is_pilot`, `coord_status`).

### 3.2 `station_aliases`

Maps any source key to a station, so a renamed or relocated source record can be linked without changing IDs.

| Column | Type | Notes |
| --- | --- | --- |
| `source_key` | text | PK |
| `station_id` | text | FK → stations, not null |
| `reason` | text | not null, e.g. "initial", "renamed in source 2027-01" |
| `created_at` | timestamptz | |

Every station has its own `source_key` as an alias (`reason = 'initial'`). Other aliases are added **only manually, with cited evidence**; the pipeline never merges series automatically. A relocated well (new coordinates in the source) becomes a **new station**, because a different location is a different measurement point, even under the same name.

### 3.3 `areas`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | text | PK, `ar_` + station hex |
| `name` | text | not null |
| `station_id` | text | FK, unique, not null |
| `boundary_geojson` | jsonb | null. Polygons are coloured only when present **and** `boundary_source` is set. |
| `boundary_source` | text | required with a boundary (`CHECK`) |
| `created_at`, `updated_at` | timestamptz | |

### 3.4 `source_snapshots`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | bigint identity | PK |
| `resource_id` | text | not null |
| `source_url` | text | not null |
| `md5` | text | not null, `~ '^[0-9a-f]{32}$'` |
| `size_bytes` | bigint | not null > 0 |
| `source_last_modified` | timestamptz | from `package_show` |
| `fetched_at` | timestamptz | not null |
| `local_path` | text | not null (private) |
| `latest_measured_at` | timestamptz | max valid measurement in the file |
| `validation_status` | text | `in ('pending','valid','invalid')` default `'pending'` (R07) |
| `validated_at` | timestamptz | null |
| `validation_note` | text | sanitized, e.g. "quality gate: 34% stations missing", "marked invalid by raw-import rollback" |
| `retained` | boolean | not null default true (retention policy, TRD §4) |

Unique (`resource_id`, `md5`). Latest downloaded / validated / published snapshots are defined in TRD §4.

### 3.5 `ingestion_runs`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | bigint identity | PK |
| `started_at`, `finished_at` | timestamptz | |
| `trigger` | text | `in ('scheduled','manual','initial')` |
| `status` | text | `in ('running','succeeded','skipped_unchanged','failed','quality_gate_failed','abandoned')` |
| `processing_fingerprint` | text | computed in TRD §4 step 3 |
| `counts` | jsonb | `{rows_read, ok, suspect:{…}, hard_invalid:{…}, duplicates:{collapsed, conflicting}, stations_present, stations_missing}` |
| `gate_results` | jsonb | each batch quality gate with its value and threshold |
| `note` | text | e.g. "recovered after crash" |
| `error` | text | sanitized; no secrets or paths |

Partial unique index on (`status`) `where status = 'running'`. Leftover `running` rows are resolved only while holding the advisory lock: **with** a linked publication → `succeeded` (recovered); **without** one → `abandoned` (TRD §4 step 10).

### 3.6 `run_snapshots` / `publication_snapshots`

| Table | Columns | Keys |
| --- | --- | --- |
| `run_snapshots` | `run_id` FK, `snapshot_id` FK, `role` (`'fetched'` or `'reused'`) | PK (`run_id`, `snapshot_id`) |
| `publication_snapshots` | `publication_id` FK, `snapshot_id` FK | PK (`publication_id`, `snapshot_id`) |

### 3.7 `readings`

| Column | Type | Notes |
| --- | --- | --- |
| `station_id` | text | PK part, FK |
| `measured_at` | timestamptz | PK part |
| `depth_m` | numeric(8,3) | not null |
| `quality_flag` | text | `in ('ok','suspect_at_or_above_ground','suspect_depth_range','suspect_jump','conflicting_duplicate')`, default `'ok'` |
| `snapshot_id` | bigint | FK, the snapshot that last supplied this value |
| `created_at`, `updated_at` | timestamptz | `updated_at` changes on revision or re-flagging |

Upsert on PK: a newer snapshot replaces the value and flag. Hard-invalid rows are only counted. Index: (`station_id`, `measured_at desc`).

### 3.8 `daily_levels`

| Column | Type | Notes |
| --- | --- | --- |
| `station_id`, `day` | text, date | PK |
| `median_depth_m` | numeric(8,3) | median of `ok` readings |
| `n_readings` | smallint | `>= 1` |
| `n_flagged` | smallint | readings excluded that day |
| `updated_at` | timestamptz | |

Recomputed for every station-day whose readings were inserted, revised or re-flagged in the run. A day left with no `ok` readings is deleted.

### 3.9 `model_versions`

One row per trained XGBoost model. A publication can use **several** model versions (one per station in M1B–M2, or a pooled model), linked through `publication_models` (R03).

**Identity:**

```
id = "mv_" + hex(sha256(canonical_json({
  scope,                         # 'single_station' | 'pooled'
  station_id,                    # single_station only, else null
  training_subset_fingerprint,   # sha256 of sorted station_ids + per-station row counts + first/last target day
  source_md5s,                   # sorted
  cleaning_config_version, feature_config_version, model_config_version,
  params, seed, training_cutoff, code_version
})))[0:24]
```

Because `station_id` and the subset fingerprint are part of the hash, distinct single-station models trained on the same files always get distinct IDs.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | text | PK (above) |
| `algorithm` | text | `'xgboost'` (`CHECK`; the only trained algorithm family) |
| `purpose` | text | `in ('forecast','borewell_l2')` |
| `training_label_source` | text | `in ('none','real','proxy','simulated')`: `none` for forecast models. A `simulated` model is never used for a non-demo publication, and its metrics are labelled "simulation self-consistency" (TRD §5.7.7). |
| `scope` | text | `in ('single_station','pooled')` |
| `station_id` | text | FK → stations; **required iff** scope = `single_station` (`CHECK`) |
| `training_subset_fingerprint` | text | not null |
| `cleaning_config_version`, `feature_config_version`, `model_config_version` | text | not null |
| `params` | jsonb | hyperparameters |
| `seed` | int | not null |
| `training_cutoff` | date | not null |
| `code_version` | text | Git commit hash, or `uncommitted-<hash>` |
| `periods` | jsonb | development, calibration and evaluation boundaries as used |
| `backtest_summary` | jsonb | metrics, bootstrap interval, warning-evaluation counts |
| `artifact_path` | text | **private** (no column grant) |
| `created_at` | timestamptz | |

A model version is written whenever a model is trained, **even if it fails the gate**.

### 3.9a `model_version_snapshots` and `publication_models`

| Table | Columns | Keys |
| --- | --- | --- |
| `model_version_snapshots` | `model_version_id` FK, `snapshot_id` FK | PK (both); the source files used for training |
| `publication_models` | `publication_id` FK, `model_version_id` FK | PK (both); every model version used by any outlook in the publication |

### 3.10 `station_model_evaluations`

One row per station considered in a publication, **including stations where training was unavailable**, so the Report Card can list every outcome (R03).

| Column | Type | Notes |
| --- | --- | --- |
| `id` | bigint identity | PK |
| `publication_id` | bigint | FK, not null |
| `station_id` | text | FK, not null |
| `model_version_id` | text | FK, **null when training was unavailable** |
| `outcome` | text | `in ('passed','failed','training_unavailable')` |
| `outcome_reason` | text | not null, e.g. "Did not beat persistence (ratio 1.04)", "Persistence error near zero; skill undefined", "Only 92 training rows (minimum 150)" |
| `n_cutoffs_eval`, `n_nonoverlap_eval` | int | null when unavailable; `n_nonoverlap_eval` is the actual greedy count (TRD §5.2) |
| `mae_xgb_m`, `mae_persistence_m`, `mae_last_year_m` | numeric(8,3) | last-year null if unavailable |
| `mae_ratio`, `mae_ratio_ci_lo`, `mae_ratio_ci_hi` | numeric(6,3) | null when flat series |
| `skill` | numeric(6,3) | null when undefined |
| `n_calibration_errors` | int | |
| `interval_lo_m`, `interval_hi_m` | numeric(8,3) | null when no supported interval |
| `interval_coverage_eval` | numeric(4,3) | |
| `error_quantiles` | jsonb | Calibration-period day-14 errors at P05…P95 (5% steps) plus `n`; used by the Borewell check (TRD §5.7.4). Null when the gate failed. |
| `exceedance_reliability` | jsonb | Evaluation-period reliability table and Brier score for station-level exceedance probabilities (F16) |
| `warning_eval` | jsonb | hits, false alarms, misses, correct quiet, forecast-unavailable count, events without forecast, lead days per event (TRD §5.3.6) |
| `evaluation_reused` | boolean | default false; true if the configuration changed after evaluation results were seen (TRD §5.2) |
| `label` | text | default `'retrospective (latest-revision data)'` |

Unique index on (`publication_id`, `station_id`, `coalesce(model_version_id, '')`), allowing several models per station (e.g. single vs pooled in M2) but no duplicates. `CHECK`: `model_version_id is null` iff `outcome = 'training_unavailable'`.

### 3.11 `publications`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | bigint identity | PK |
| `run_id` | bigint | FK, unique |
| `published_at` | timestamptz | not null |
| `kind` | text | `in ('normal')`; rollbacks don't create publications, they switch `is_current` and set `note` |
| `processing_fingerprint` | text | not null; unique (TRD §4 step 3) |
| `is_current` | boolean | not null default false |
| `note` | text | e.g. "Made current again by rollback on 2026-12-10: model bug in 15" |

Model versions are linked through `publication_models` (§3.9a), not stored on the publication (R03).

- **At most one current:** partial unique index `where is_current`.
- **At least one current:** a deferred constraint trigger on `publications` checks at commit that, once any publication exists, `count(*) where is_current = 1`.
- Rollback switches the flag in one transaction (TRD §12.1).

### 3.12 `issued_outlooks` (append-only)

| Column | Type | Notes |
| --- | --- | --- |
| `id` | bigint identity | PK |
| `publication_id`, `station_id` | | FKs; unique together |
| `issued_at` | timestamptz | not null |
| `measured_at` | timestamptz | exact last valid reading time used |
| `measurement_day` | date | t0 |
| `latest_depth_m` | numeric(8,3) | depth at t0 as used |
| `target_day` | date | t0 + 14 |
| `available` | boolean | not null |
| `unavailable_reason` | text | required when not available |
| `predicted_change_m`, `predicted_depth_m` | numeric(8,3) | null when unavailable |
| `interval_lo_m`, `interval_hi_m` | numeric(8,3) | null when unsupported |
| `model_version_id` | text | FK; the **exact** model version that produced this outlook; null when unavailable for lack of a model. Must be in this publication's `publication_models` (trigger check). |

Index (`station_id`, `issued_at desc`).

### 3.13 `issued_warnings` (append-only)

| Column | Type | Notes |
| --- | --- | --- |
| `id` | bigint identity | PK |
| `publication_id`, `station_id` | | FKs; unique together |
| `outlook_id` | bigint | FK, null |
| `issued_at` | timestamptz | |
| `measured_at`, `measurement_day`, `latest_depth_m` | | as used |
| `baseline_day`, `baseline_depth_m`, `observed_duration_days` | date, numeric, smallint | observed baseline actually used (±2 days) and its duration d (12–16) |
| `observed_window_valid_days` | smallint | valid days out of 15 (completeness rule) |
| `observed_change_m`, `observed_percentile`, `observed_reference_n`, `observed_reference_years` | numeric / int | null when unavailable |
| `observed_state` | text | `in ('unusual','normal','unavailable')` |
| `forecast_change_m`, `forecast_percentile`, `forecast_reference_n`, `forecast_reference_years` | numeric / int | null when unavailable |
| `forecast_state` | text | `in ('unusual','normal','unavailable')` |
| `status` | text | `in ('watch','no_unusual_decline','insufficient_data')`, consistent with the TRD §5.3.4 table (`CHECK`) |
| `trigger` | text | `in ('observed','forecast','both')`, required iff status = watch |
| `severity_band` | smallint | 1–3 iff watch |
| `observed_evidence`, `forecast_evidence` | smallint | 0–100, null when unavailable |
| `evidence_band` | text | `in ('high','medium','low')`, the band of the severity-setting trigger, from the stored integer score: high ≥ 75, medium 50–74, low < 50 (`CHECK` consistent with the score) |
| `severity_capped` | boolean | true when the small-sample cap applied (TRD §5.3.3) |
| `missing_days_28` | smallint | shown as a fact |
| `season_depth_percentile` | numeric(5,1) | D(t0) vs prior-year same-season daily medians; null when < 2 prior years |
| `l0_stress` | text | `in ('high','elevated','normal','not_assessable')` (TRD §5.7.3) |
| `catalog_version` | text | Action catalog version used for this warning's `issued_actions`; null for M1B–M1C fallback actions |
| `evidence_reason`, `status_reason`, `action_text` | text | as shown |
| `is_new_watch` | boolean | watch now, and not watch (or a lower band) in the previous current publication |

Indexes: (`station_id`, `issued_at desc`); (`publication_id`, `status`, `severity_band desc`).

### 3.14 `exploitation_units`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | text | PK = `slug(unit_type, district, name) + '_' + assessment_year` |
| `unit_type` | text | `in ('mandal','block','district')` |
| `name`, `district` | text | |
| `assessment_year` | int | part of identity |
| `category` | text | exact official label for that edition, plus `category_code` normalized |
| `extraction_pct` | numeric(6,2) | |
| `geometry_geojson` | jsonb | not null |
| `source_name`, `source_url`, `geometry_source`, `licence_note` | text | not null |

Unique (`unit_type`, `district`, `name`, `assessment_year`).

### 3.15 `public_refresh_status`

Written by the pipeline only. Safe for public reads.

| Column | Type | Notes |
| --- | --- | --- |
| `resource_id` | text | PK |
| `resource_label` | text | e.g. "Telemetry 2026–2030" |
| `last_attempt_at`, `last_attempt_status` | timestamptz, text | status from the run (no error text) |
| `last_success_at` | timestamptz | |
| `last_source_change_at` | timestamptz | when the MD5 last changed |
| `latest_downloaded_md5`, `latest_validated_md5`, `latest_published_md5` | text | R07 snapshot states (hashes only) |
| `latest_measured_at` | timestamptz | |

### 3.16 M3 tables (separate migrations)

| Table | Columns | Notes |
| --- | --- | --- |
| `profiles` | `user_id` uuid PK FK → `auth.users` on delete cascade; `whatsapp_opt_in` bool; `consent_version` text; `consent_at` timestamptz; `deletion_requested_at` timestamptz; audit | Created by trigger on sign-up; the phone number stays in `auth.users` |
| `saved_areas` | `user_id` uuid default `auth.uid()`, `area_id` FK; `created_at` | PK (`user_id`, `area_id`); max 50 per user (trigger, proposal) |
| `alert_deliveries` | `id`; `user_id`; `warning_id`; `channel` (`'whatsapp'`); `status` in (`pending`,`sent`,`failed`,`unknown`); `attempts` smallint; `provider_message_id` (private); `error_code` (private); `created_at`, `updated_at` | Unique (`user_id`, `warning_id`, `channel`); state machine in TRD §5.6 |

**Alert status access (R05, M3 acceptance requirement):**
- Grant `SELECT (id, user_id, warning_id, channel, status, updated_at)` on `alert_deliveries` to `authenticated`, with **no grant** on `provider_message_id`, `error_code` or `attempts`.
- RLS policy `alert_owner_select`: `for select to authenticated using (user_id = auth.uid())`. No client insert, update or delete.
- `v_my_alert_status` (`security_invoker = true`) selects only those granted columns, joined with public `issued_warnings` and `areas` for the area name. Because the invoker holds the column grants and the RLS policy applies, the view works without elevated privileges and returns only the caller's rows.
- Test T-AUTH-2a: user A can't see B's rows, and selecting `provider_message_id` or `error_code` fails.

Account deletion: `request_account_deletion()` sets `deletion_requested_at`. The pipeline deletes the user with the Admin API on its next run, and cascades remove their rows.

### 3.17 `action_catalog` (M2)

| Column | Type | Notes |
| --- | --- | --- |
| `version` | text | PK part, e.g. `v1` |
| `action_id` | text | PK part, e.g. `A06` |
| `scope` | text | `in ('area','society')` |
| `audience` | text | `in ('community','water_board')` |
| `tier` | text | `in ('verify','no_regret','operational','supply_change')` (proportionality) |
| `payload` | jsonb | title, steps, reason template, timing, effort band, conditions, exclusions, sources `[ {title, publisher, year, url, verified: bool} ]` |
| `created_at` | timestamptz | |

Rows are immutable once loaded (trigger). A changed catalog gets a new version. Loaded by the pipeline from `backend/config/action_catalog.<version>.json`.

### 3.18 `issued_actions` (M2, append-only)

| Column | Type | Notes |
| --- | --- | --- |
| `id` | bigint identity | PK |
| `warning_id` | bigint | FK → `issued_warnings`, not null |
| `catalog_version`, `action_id` | text | FK → `action_catalog` |
| `audience` | text | `in ('community','water_board')` |
| `rank` | smallint | 1 = headline |
| `rendered_title`, `rendered_reason` | text | as shown |

Unique (`warning_id`, `audience`, `rank`). Society-scope actions are **not** stored: they're computed in the browser from private inputs.

### 3.19 M3 borewell tables

| Table | Columns | Notes |
| --- | --- | --- |
| `borewell_profiles` | `id` uuid PK; `user_id` FK on delete cascade, default `auth.uid()`; `area_id` FK; `label` text; `pump_depth_m`, `drilled_depth_m` numeric; `water_struck_depths_m` jsonb (sorted numeric list); `static_level_m` numeric, `static_level_on` date; `pumping_level_m` numeric; `min_need_kl`, `pumping_hours`, `sump_kl` numeric; `storage_consent_version` text, `storage_consent_at` timestamptz; audit | Max 5 per user (proposal). `CHECK pump_depth_m < drilled_depth_m` when both are present. |
| `borewell_events` | `id` bigint identity PK; `profile_id` FK on delete cascade; `event_type` in (`dry`,`low_yield`,`normal_check`,`recovered`); `started_on`, `ended_on` date; `yield_lph` numeric; `notes` text (≤ 500); `label_consent` boolean default false; `label_consent_at` timestamptz; `created_at` | `CHECK ended_on >= started_on`. An event counts as a failure label only if it meets TRD §5.7.1 **and** `label_consent` is true. |

Labels are read only by the pipeline for L2 training. Individual records are never published; only aggregate counts appear on the Report Card ("collecting data n/30").

## 4. Views and public interfaces

All views use `security_invoker = true` and select only granted columns.

| Object | Contents |
| --- | --- |
| `v_current_status` | One row per mapped area (pilot, `coord_status in ('plausible','confirmed')`): area, station, display coordinates and provenance, `last_measured_at` (live), the current publication's warning and outlook with their input `measured_at`, and computed fields per TRD §5.3.5: `station_stale`, `input_stale`, `outlook_active` (today ≤ `target_day` and not `input_stale`), `has_newer_readings`, `is_rolled_back` (current ≠ newest normal publication), `effective_status` (`insufficient_data` when `last_measured_at` is null, `station_stale` or `input_stale`; otherwise the issued status) |
| `v_issued_history` | `issued_warnings` joined with `issued_outlooks` and `publications.published_at`, for history feeds |
| `v_report_card` | For the current publication: every `station_model_evaluations` row (**passed, failed and training_unavailable**) joined with public columns of `model_versions` (no `artifact_path`) |
| `v_unverified_stations` | Pilot-district stations with `conflict`/`unverified` coordinates and their notes |
| `v_public_snapshots` | Provenance: `resource_id`, `md5`, `source_last_modified`, `fetched_at`, `latest_measured_at`, `validation_status` for snapshots linked to any publication. **No `local_path`.** |
| `public_refresh_status` | Table (§3.15) |

**Test requirement (T-AUTH):** every object above is queried as `anon` in an automated test, and so are the internal tables (expected to be denied).

## 5. Row-level security and grants

| Object | anon | authenticated | Pipeline |
| --- | --- | --- | --- |
| `stations` (all but `source_key`), `areas`, `daily_levels`, `publications`, `publication_models`, `issued_*`, `station_model_evaluations`, `exploitation_units`, `public_refresh_status`, public views | SELECT | SELECT | all |
| `readings` | SELECT, **pilot stations only** (RLS `using (station_id in (select id from stations where is_pilot))`), all columns including `quality_flag`, except `snapshot_id` | same | all |
| `model_versions` | SELECT on public columns (not `artifact_path`) | same | all |
| `source_snapshots` | none (public provenance via `v_public_snapshots`, a column-granted subset) | none | all |
| `ingestion_runs`, `run_snapshots`, `publication_snapshots`, `model_version_snapshots`, `station_aliases` | none | none | all |
| `alert_deliveries` (M3) | none | SELECT on granted columns, own rows (§3.16) | all |
| `profiles` (M3) | none | SELECT/UPDATE own (`opt_in`, `consent_*` columns only) | all |
| `saved_areas` (M3) | none | SELECT/INSERT/DELETE own | all |
| `v_my_alert_status` (M3) | none | SELECT (own rows via RLS) | — |
| `action_catalog`, `issued_actions` (M2) | SELECT | SELECT | all |
| `borewell_profiles`, `borewell_events` (M3) | none | SELECT/INSERT/UPDATE/DELETE own (RLS via `user_id`, or the profile's `user_id` for events) | read for L2 only (consented events) |

`v_public_snapshots` is a `security_invoker` view, so `anon` gets `SELECT` on exactly its listed columns of `source_snapshots` plus an RLS policy limiting rows to publication-linked snapshots. `local_path` and `validation_note` stay ungranted.

RLS is enabled on every table; these grants and policies are the only access.

## 6. Validation rules

| Rule | Tier | Action |
| --- | --- | --- |
| Missing expected columns / unreadable file | Structural | Fail run; keep publication |
| Batch gates: station loss > 20%, hard-invalid > 10%, latest measurement goes backwards (proposals) | Batch | `quality_gate_failed`; keep publication |
| Timestamp unparseable; non-numeric; \|value\| ≥ 1000 | Hard-invalid | Reject, count |
| Source value ≥ 0 | Suspect | Store, flag `suspect_at_or_above_ground` |
| Depth > 100 m (proposal) | Suspect | Store, flag `suspect_depth_range` |
| Jump > 5 m vs trailing 24 h median (proposal, past-only) | Suspect | Store, flag `suspect_jump` |
| Same station and time, values differ > 0.01 m | Suspect | Store median, flag `conflicting_duplicate` |
| Same station and time, values within 0.01 m | — | Collapse |
| Coordinates shared (4 dp) with a different series | Station | `coord_status = 'conflict'` |

Suspect thresholds are reviewed on the pilot stations in M1A, before modelling (task M1A-04).

## 7. Retry and idempotency

- Snapshots are unique on (`resource_id`, `md5`); readings and daily levels upsert on natural keys; issued records are unique per (`publication_id`, `station_id`); alerts are unique per (`user_id`, `warning_id`, `channel`) with the pending → sent/failed/unknown state machine.
- A crashed run leaves no partial publication (single transaction). The next run, holding the lock, marks it `succeeded` (recovered) if its publication committed, or `abandoned` if not.
- `publications.processing_fingerprint` is unique, so the same input and configuration can't be published twice. A failed attempt leaves no publication, so it's retried (R07).
- Exactly one current publication is enforced at commit (§3.11).
