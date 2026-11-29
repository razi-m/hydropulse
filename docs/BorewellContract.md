# CT-06: Borewell check L1 math (producer proposal `ct06-proposal-1`)

**Status:** proposal by Claude (producer), 2026-11-29. CT-06 stays `draft` until Codex agrees and the user approves. It restates and completes TRD §5.7.1–5.7.4; where they differ, the TRD governs. Items marked **(new)** fill a gap the approved documents leave open.

**Reference files (Claude worktree)**

| File | Content |
| --- | --- |
| `ml/hydropulse_ml/borewell.py` | Pure Python evaluator (standard library only) |
| `backend/config/borewell_vectors.proposal-1.json` | Hand-written shared vectors; TypeScript tests read them read-only |
| `ml/tests/test_borewell.py` | Python run of the vectors |

All values in the vectors are fixtures. They satisfy no real-data gate. The TypeScript evaluator runs in the browser; profile data is never sent or stored on a server.

## 1. Request

| Key | Content |
| --- | --- |
| `today` | IST calendar date, `YYYY-MM-DD` |
| `draft` | The browser draft with Codex's names: `depthUnit` (`m`, `ft`), `pumpDepth`, `drilledDepth`, `waterStruckDepths`, `restingLevel`, `restingDate`, `pumpingLevel`, `dailyNeed`, `pumpingHours`, `sumpSize`, `pastEpisodes` (strings) |
| `well_location` **(new)** | `{latitude, longitude}` or null. Browser-only |
| `station` | `station_id`, `display_name`, `coord_status`, `display_latitude`, `display_longitude` (CT-02 names) or null |
| `daily_levels` | rows `{station_id?, day, median_depth_m, n_readings?}` |
| `observed` | `{measurement_day, observed_change_m, observed_duration_days}` from the current warning, or null |
| `outlook` | `{available (view: outlook_available), measurement_day, target_day, predicted_depth_m}` or null |

Unapproved flags are a separate argument; the default is none.

## 2. Units and validation

- Output depths are metres below ground, larger is deeper. 1 ft = 0.3048 m exactly. `dailyNeed` and `sumpSize` are kL, `pumpingHours` hours per day; none of the three enters the L1 math.
- Number syntax: trimmed `[0-9]+(\.[0-9]*)?` or `\.[0-9]+`. Water-struck depths split on comma or newline; empty items are errors. Past episodes split on comma.
- Convert to metres, then round to 3 decimals, halves away from zero: `floor(|x|*1000 + 0.5 + 1e-7)/1000`, no negative zero. Each derived value (offset, drawdown, estimate, margin) is rounded the same way, and later steps and comparisons use the rounded value. Water-struck depths are de-duplicated and sorted.
- Error codes per field; a later rule replaces an earlier one (as in Codex's code):

| Field | Codes |
| --- | --- |
| `depthUnit` | `unknown_unit` |
| `pumpDepth` | `required`, `not_positive_decimal`, `not_shallower_than_drilled` (pump ≥ drilled) |
| `drilledDepth`, `dailyNeed`, `sumpSize` | `not_positive_decimal` |
| `restingLevel` | `not_nonnegative_decimal`, `deeper_than_drilled`, `required_with_date` |
| `pumpingLevel` | `not_nonnegative_decimal`, `deeper_than_drilled`, `deeper_than_pump` **(new**: a running pump can't draw water from below its setting; equality allowed), `shallower_than_resting` |
| `waterStruckDepths` | `not_positive_list`, `deeper_than_drilled` |
| `restingDate` | `invalid_date` (not a real date, or after today), `required_with_level` |
| `pumpingHours` | `not_positive_decimal`, `above_24` |
| `pastEpisodes` | `invalid_date`, `duplicate_date` |

A resting level below the pump is allowed (the well may be dry at the pump). No maximum depth is defined (open decision O7). Any error gives mode `invalid_input` and no numbers.

Malformed producer data (bad or duplicate day, non-positive or non-finite median, unknown `coord_status`, coordinates out of range, duration outside 12–16, target ≠ measurement day + 14) raises an error; it isn't a user state.

## 3. Station eligibility, distance and date matching

| Topic | Rule |
| --- | --- |
| Usable position **(new)** | `coord_status` `plausible` or `confirmed` with both display coordinates. `conflict` and `unverified` give no distance, even if coordinates are supplied |
| Wording | `position` = `reported_unverified` (plausible; show "position as reported by the source, not verified", distance approximate), `confirmed`, or `unavailable` (D-08) |
| Distance | Haversine, radius 6371.0 km, rounded to 3 decimals; show 1 decimal |
| Boundary | Eligible when the rounded distance ≤ 3.000 km (inclusive) |
| Preselection | Smallest rounded distance; tie: smallest `station_id` (code-point order). None within 3 km: preselect nothing |
| Beyond 3 km **(new)** | `unavailable` / `station_beyond_3km`; no station level in the result |
| Unknown distance **(new)** | No usable position, or no well location: `station_context_only`. A well estimate needs a computable distance within 3 km |
| Daily values | A row with null median or `n_readings` 0 is missing. Flagged readings are already excluded from the median; `n_flagged` doesn't disqualify a day. Rows after today and other stations' rows are ignored. Nothing is filled in or interpolated |
| D(t0) | Latest valid daily median on or before today |
| Stale | today − t0 > 7 days: context only. Exactly 7 is fresh |
| Date match | Valid day with the smallest \|day − `restingDate`\| ≤ 3 IST calendar days; tie: the **earlier** day. `day_difference` = station day − resting date |
| Age of the resting measurement | No limit is approved; `resting_age_days` is returned (O3) |

## 4. Modes and computation

| `mode` | When | Content |
| --- | --- | --- |
| `invalid_input` | any validation error | `input_errors` only |
| `unavailable` | `no_station`; `station_beyond_3km`; `no_station_level` | inputs, station |
| `station_context_only` | in this order, all that apply: `station_position_unavailable` or `well_location_unavailable`; `station_stale`; `no_resting_level` or `no_station_reading_within_3_days`; `estimate_above_ground` (only if nothing else applies) | station level, its published change, the user's depths and drawdown. No offset, estimate, margin, day count or probability, and **no difference between a station level and a user depth** |
| `well_estimate` | otherwise | below |

- o = resting − D(matched day); s = pumping − resting. Unknown s: 0 in the estimate, `drawdown_m` null, `known` false, caveat `drawdown_unknown`.
- P0 = D(t0) + o + s. A negative P0 is not shown (`estimate_above_ground`, **new**).
- Yield: Dy = shallowest water-struck depth **strictly** deeper than P0; M_yield = Dy − P0. Otherwise null with `water_struck_unknown` or `level_at_or_below_all_water_struck` (the second is adverse: don't show it as "no data").
- Dry: Dc = min(pump − 3 m, deepest water-struck depth); M_dry = Dc − P0. **The 3 m is "(proposal)".** Without the flag `pump_submergence`: Dc and M_dry null, `dry_reason` `submergence_allowance_unapproved`. Dropping the allowance instead would overstate the margin, so no substitute is computed. `dry_basis` is `deepest_water_struck` only when that depth is strictly shallower than pump − 3.
- Outlook active: `available`, today ≤ `target_day` **and** today − `measurement_day` ≤ 7. Then P14 = predicted depth + o + s, target margins = Dc − P14 and the same Dy − P14. No forecast is released today, so these are always null in operation.
- "If the recent rate continued" (needs M_dry, so it is unavailable without the flag): M_dry ≤ 0: `already_reached`, 0 days, whatever the rate. Else use the current warning's observed change ΔO over d days, if today − its measurement day ≤ 7 **(new)**. Rate per 14 days = ΔO·14/d, must be ≥ 0.10 (compared at 6 decimals). days = M_dry·d/ΔO, rounded to 6 decimals; > 60: `more_than_60` (days null); else `days` = floor. Counted from t0 (`from_day`), not from today. A what-if, not a forecast.

## 5. Output (every key always present)

| Key | Type; null when |
| --- | --- |
| `contract`, `mode`, `reasons[]`, `input_errors{}`, `caveats[]`, `unapproved_applied[]` | never null |
| `inputs` {`pump_depth_m`, `drilled_depth_m`?, `water_struck_depths_m[]`, `resting_level_m`?, `resting_day`?, `pumping_level_m`?} | whole object: invalid input |
| `station` {`station_id`, `display_name`, `coord_status`, `position`, `distance_km`?} | no station or invalid input |
| `station_level` {`day`, `depth_m`, `age_days`, `stale`, `recent_change`? {`change_m`, `duration_days`, `measurement_day`}} | unavailable or invalid |
| `offset` {`offset_m`, `resting_day`, `station_day`, `station_depth_m`, `day_difference`, `resting_age_days`} | all null outside `well_estimate` |
| `drawdown` {`drawdown_m`?, `known`} | `drawdown_m` unknown, or unavailable/invalid |
| `estimate` {`pumping_level_m`, `station_day`} | outside `well_estimate` |
| `current` {`dry_risk_depth_m`, `dry_margin_m`, `dry_basis`, `dry_reason`, `yield_risk_depth_m`, `yield_margin_m`, `yield_reason`} | values with a reason; reason null when the value is set |
| `target` {`day`, `pumping_level_m`, `dry_margin_m`, `yield_margin_m`, `reason`} | `reason`: `no_well_estimate` without an estimate, else `no_released_forecast` or `forecast_expired` |
| `probability` {`dry`, `yield`, `n_errors`, `reason`} | **always null today**. Reason, first that applies: `no_released_forecast`, `forecast_expired`, `no_well_estimate`, `probability_not_implemented` |
| `risk_band`, `risk_band_reason` | null / `risk_bands_unapproved`; with the flag: `not_assessable` / `probability_unavailable` |
| `recent_rate` {`state`, `days`, `rate_m_per_14_days`, `from_day`, `reason`} | `reason`: `dry_margin_unavailable`, `recent_rate_unavailable`, `recent_rate_stale`, `recent_rate_below_threshold` |

Caveat codes and wording are in `CAVEATS` (`borewell.py`). Always: `hard_rock`, `station_not_your_well`, `mechanical_faults`, `general_guidance`. Conditional, in this order: `context_only`, `drawdown_unknown`, `fractures_unknown`, `position_unverified`, `station_stale`. Every result also names the station and its distance, or says the distance is unavailable.

## 6. Probability (specified, not implemented)

The M1B release gate failed. No forecast is released and `error_quantiles` is null, so no probability exists and none may be derived from other fields.

Proposed rule for a future release **(new, O4)**:

1. Release: `well_estimate`; outlook active; the station's evaluation `passed` with the **same** `model_version_id` as the outlook; `error_quantiles` non-null with `n` ≥ 30 and all 19 keys.
2. x = Dc − (predicted depth + o + s), rounded to 3 decimals: the smallest error that reaches Dc. k = number of the 19 quantile values (rounded to 3 decimals) with e ≥ x. Equality counts; repeated values each count. No interpolation or extrapolation.
3. Share k/19, shown to the nearest 5%. k = 0: "less than 5%". k = 19: "more than 95%". Never 0% or 100%. State "based on n past forecast errors".
4. Same for Dy; null when Dy is null. Dry probability also needs Dc.
5. Expiry follows §4 (outlook active). An expired outlook shows no probability.

This is a share of quantile points, an approximation of the TRD's "share of calibration-period errors" (raw errors aren't published).

## 7. Unapproved values

| Value | Source | Behaviour |
| --- | --- | --- |
| 3 m pump submergence | TRD §5.7.4 "(proposal)" | flag `pump_submergence`, off |
| Risk band thresholds (P 0.5 / 0.2; margins 2 m / 5 m / yield 2 m) | TRD §5.7.4 "(proposal)" | flag `risk_bands`, off; helper `proposed_risk_band` only |
| 3 km radius | TRD §5.7.4 states it; UserFlows §4 calls the search radius a proposal | applied (O5) |

The product must call the evaluator without flags until the user approves a value.

## 8. Open decisions

| ID | Question | Recommendation |
| --- | --- | --- |
| O1 | Approve the 3 m submergence allowance? Without it there is no dry margin or day count | Approve as a labelled assumption, or leave off; no silent zero |
| O2 | Approve the risk bands; are margins "now" or day 14? | Keep off until a forecast is released; then day-14 margins |
| O3 | Maximum age of the resting measurement? | Show the age now; consider one season after domain advice |
| O4 | Quantile rule of §6 | Adopt before any release |
| O5 | Confirm 3 km, inclusive | Confirm |
| O6 | Well estimate with no usable position or no well location? | No; context only. Add an on-device location pick to the form |
| O7 | Upper bound for depths? | None now; revisit with CGWB well statistics (BW-R1) |
| O8 | Pumping level has no date; may it differ from the resting date? | Ask users to measure both on one day; no new field yet |
| O9 | M3 column names `static_level_m`, `static_level_on` (Schema §3.19) differ from `restingLevel`, `restingDate` | Map in CT-09 |

## 9. Gaps in the current frontend (`d46e713`)

| Location | Gap |
| --- | --- |
| `borewellProfile.ts:83-87` | No `deeper_than_pump` rule; errors are sentences, vectors use codes. The feet fixture (`borewell-profile.test.mjs:57-58`: pump 100, pumping 120) would then be invalid |
| `borewellProfile.ts:30-33` | `toMetres` doesn't round to 3 decimals |
| `BorewellCheck.tsx:54`, `PublishedHistory.tsx:250` | Receives only a station name: no id, `coord_status`, coordinates, daily levels, observed change or outlook; no well location input |
| `AtlasPages.tsx:68` | No station at all (correctly gives `unavailable`) |
| `BorewellCheck.tsx:190` | "Nearby station context" without a distance or a 3 km check |
| `BorewellCheck.tsx:193` | Lacks "real risk is higher" |
| `BorewellCheck.tsx:195` | "Water column and pump margin": use dry-risk and yield-risk margins |
| `BorewellCheck.tsx:200` | No "General guidance, not an engineering survey." |
