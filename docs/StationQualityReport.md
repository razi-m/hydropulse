# HydroPulse: station quality screening (146 pilot areas)

| | |
| --- | --- |
| **Status** | Diagnostic evidence only (2026-11-29). No rule, threshold, eligibility, station note or publication code changed. No station and no Watch is verified |
| **Data** | Local publication `000001_run2` (checksums verified) and the two original files (MD5 verified, read-only), data to 2026-11-27 |
| **Code** | `ml/hydropulse_ml/quality.py`, `quality_run.py`, `ml/tests/test_quality.py` |
| **Outputs** | `ml/artifacts/quality/`: `station_quality.csv` and `.json`, `watch_review.json`, `quality_summary.json` |
| **Locked evaluation** | No forecast or model error was computed. **2026 levels were inspected descriptively**, including those of the 15 stations in `ml/research/candidates.json` |

## 1. Method

From `ml\`: `python -m hydropulse_ml.quality_run`. It reuses the loader, cleaning, daily series, the M1A audit's band and unchanged-day measures and the Watch rule. At all 146 stations, valid original rows minus removed duplicates equal the publication's readings. Two real runs gave byte-identical outputs (about 35–55 s, peak memory 444 MB).

All screening thresholds below are **unapproved heuristics**. A flag means "look at this series", not "faulty sensor". The seasonal flag was split in two, and the Watch sensitivity concern narrowed to the preceding day, after the first real run.

## 2. Counts across the 146 areas

| Flag | Heuristic | Areas |
| --- | --- | --- |
| `stale` (approved rule, at 11-27; the publication counts 39 at its 11-29 issue day) | no daily level for more than 7 days | 37 |
| `single_reading_latest_day` | current station whose latest day has one `ok` reading | 106 of 109 current |
| `long_gap` | longest gap > 30 days | 120 |
| `low_coverage_365d` | under 75% of the last 365 days | 36 |
| `recent_missing_days` | current, 5 or more of the last 28 days missing | 15 |
| `stuck_run` | identical consecutive readings for 7 days or more | 0 (longest 5.5 days) |
| `dense_depth_band` | one 0.1 m band holds 15% or more of days | 18 |
| `near_shallowest_band` | such a band with at most 5% of days shallower | 3: Bachupally, Kummariwadi, Sanjeevaiah Park |
| `abrupt_daily_step` | adjacent-day change of at least 1 m and 10 times the median step | 114 |
| `persistent_level_shift` | such a step still present in 7-day medians | 95 (15 in the last 90 days) |
| `level_shift_across_gap` | 5 m or more across a gap over 7 days | 44 |
| `high_flag_share` | 5% or more of readings not `ok` | 41 |
| `irregular_sampling_365d` | last year: under 95% on 00/06/12/18, or under 80% of days with 4 readings | 12 |
| `large_between_year_difference` | same-month medians differ by 10 m or more | 45 |
| `opposed_seasonal_shape` | a pair of years with negatively correlated monthly medians | 60 |
| `shared_coordinates` | same 4-decimal coordinates as another series | 26 |
| `similar_name` | same name apart from a trailing number (telemetry codes ignored) | 20 |
| `related_series` | near-identical, constant-offset or very highly correlated pairs | 0 |

Every area trips at least one flag; only 15 of the 109 current areas trip none of the flags for stuck values, bands, steps, shifts, flag share, sampling, shared coordinates, related series, recent gaps or coverage. **The step and shift heuristics flag most stations, so they do not separate good from bad series**; real recharge and pumping can produce the same pattern.

Other measurements:

- **Flags:** 21,205 at-or-above-ground readings (105 areas), 1,826 jumps (64), 293 over 100 m (4), no conflicting readings. 2 hard-invalid rows (1 area). No duplicate timestamps among pilot stations.
- **Precision:** source values have up to 3 decimals and 0.001 m steps; no area has 95% of values on a 0.1 m grid.
- **Coverage (station median):** 41% in 2024, 71% in 2025, 92% in 2026; longest gap 78.5 days (maximum 602; 29 areas over 180).
- **Metadata:** one raw spelling per station. Coordinates are 120 unverified and 26 conflicting. The files carry no sensor, depth or calibration metadata.

## 3. The 10 Watches

All 10 issued observed triggers were reproduced from the publication. Changes are deeper water over 14 days. "NOW" is the number of non-overlapping windows in the reference; "excess" is the change minus the largest reference value.

| Area (station) | Change, band | Reference n / years / NOW / excess | What drives it | Classification |
| --- | --- | --- | --- | --- |
| Nadivanaparthy (`st_0f981712830a`), to 11-26 | 0.39 m, 2 (capped) | 36 / 3 / 5 / 0.08 m; one year gives 1 value, 2025 mostly rising | Steady; largest day step 28% | Concerns: latest day 1 reading; 5% or more of history flagged |
| Nanakramguda_1 (`st_16660a71b89d`, candidate) | 1.19 m, 3 | 59 / 2 / 6 / 0.59 m | Gradual; within-day range 0.30 m | Concerns: latest day 1 reading |
| Ippalapalle (`st_37d256ada17d`) | 0.34 m, 3 | 95 / 4 / 10 / 0.08 m | Gradual and smooth | Concerns: latest day 1 reading |
| Pirjadiguda (`st_5a4f33da4cfc`), to 11-23 | 3.32 m, 3 | 87 / 3 / 9 / 1.04 m; 2025 differs from earlier years | Noisy (within-day range 0.51 m); last step 1.49 m (45%) | Concerns: latest day 1 `ok` reading of 4; 32 flagged readings in the window (source +1.0), so daily levels rest on 1–2 readings; 2-day gap 11-06 to 07; 5 of the last 28 days missing |
| Pedda Shapoor (`st_67dd549de04f`) | 1.92 m, 3 | 88 / 3 / 9 / 1.09 m | Gradual and smooth | Concerns: latest day 1 reading |
| Govt. Polytechnic, Masab Tank (`st_72e755954149`) | 1.13 m, 2 (capped) | 34 / 2 / 4 / 0.23 m | Gradual and smooth | Concerns: latest day 1 reading |
| Kothapet_2 (`st_7d4a77b1af73`, candidate), to 11-24 | 0.63 m, 3 | 60 / 2 / 6 / 0.05 m | One day step 0.28 m (45%); not unusual ending 11-22 or 11-21 (recent) | Concerns: latest day 1 reading |
| Kapra_1 (`st_7fc212aed36c`) | 0.49 m, 2 (capped) | 45 / 2 / 5 / 0.09 m | **One 00:00 reading: +0.33 m from the previous reading (69%)** | Concerns: latest day 1 reading; **ending 11-26 the change is 0.16 m, normal** |
| Ameerpet_1 (`st_f20fc16554a5`) | 0.66 m, 3 | 56 / 2 / 6 / 0.13 m | Gradual; flat over the last 4 days | Concerns: latest day 1 reading; coordinates shared with Gaganpahad, whose change differs |
| China Kandiguda (`st_f2e131e04e41`) | 0.95 m, 2 (capped) | 43 / 2 / 5 / 0.07 m | Gradual; not unusual ending 11-24 | Concerns: latest day 1 reading |

- **Latest day:** this concern applies network-wide (a one-off check, not in the saved outputs: 95 current stations end with a 00:00 reading on 11-27), so it reflects where the data end, not these sensors. Across the last 90 days, the median 00:00 step is 0.000 m.
- Apart from Kapra_1, each change is still unusual ending the day before. Each of the 10 stays unusual with every available alternative baseline day (±2 days).
- **Neighbours (context only; positions unverified):** China Kandiguda and Kapra_1 (2.4 km apart) are both unusual. Ameerpet_1 is also an unusual neighbour of Pedda Shapoor (11 km). Other neighbours are normal, unavailable or without a level that day. Neither agreement nor disagreement confirms a Watch.
- **Reference quality:** 2–4 prior years and 4–10 non-overlapping windows. Monthly shapes are opposed between some years at Nadivanaparthy, Nanakramguda_1, Ippalapalle, Pirjadiguda and Kothapet_2; same-month levels differ by 10 m or more at Nanakramguda_1, Pirjadiguda, Pedda Shapoor and Kothapet_2. Percentile 100 means "above these few past windows", not rare in any long-term sense.

## 4. Limitations

- One source, latest revision only. No field, logger or independent measurement: automated checks cannot confirm local conditions or find a smooth drift or a mis-set sensor.
- Thresholds are uncalibrated; no labelled faults exist. Steps are measured between daily medians, so slower faults pass.
- Seasonal flags mix data problems with real differences between wet and dry years, and early years are sparse.
- Time zone remains an assumption (IST).
- Similar-name and correlation checks cover pilot stations only; shared coordinates are checked against all stations when the identity artifact is present.
- The reused M1A function also computes, in memory, the share of near-zero 14-day changes by year; it is not written or reported here.

## 5. Decisions proposed (none applied)

| ID | Question | Recommendation |
| --- | --- | --- |
| Q-1 | Should a one-reading latest day set a warning? | Evaluate a minimum reading count (or the last complete day) on development data, then decide through a rule change. Meanwhile disclose the count with each Watch |
| Q-2 | Kapra_1 Watch rests on one reading | Present as needing verification; re-check at the next refresh. Do not edit the issued record |
| Q-3 | Pirjadiguda has recurring +1.0 source values | Ask the publisher what +1.0 means; consider a station note after the answer |
| Q-4 | Show screening concerns to users? | Not until thresholds are reviewed; step and seasonal flags are too broad |
| Q-5 | Further evidence | Station audits (as in M1A) and independent local readings for Watch areas |
