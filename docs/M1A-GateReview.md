# HydroPulse: M1A gate review package (data feasibility)

| | |
| --- | --- |
| **Status** | **M1A gate approved by the user 2026-11-29.** Integrated into `master` at `cd3d807`. Decisions D1–D8 approved with conditions (`.ai-context/DECISIONS.md`). No independent review took place (removed by PA-08) |
| **Review snapshot** | `b9845c3` on `claude/implementation` (code); this report and the matching TRD notes are on `master` |
| **Data** | `gwl_2021_2025.csv` (MD5 `ca275a7216f9fe97540a31d311511f88`), `gwl_2026_2030.csv` (MD5 `6e2e70cf6688fe2b41340b1e53908b23`); reference date 2026-11-27 |
| **Verdict (implementer's recommendation)** | **Feasible with conditions.** Keep Bachupally as the M1 station, subject to decisions D1–D8 |

## 1. Gate criteria

| Criterion (ImplementationPlan §1) | Result |
| --- | --- |
| T-DATA passes | Pass locally |
| T-LOCAL passes | Pass locally, covering the full run |
| T-RAW-RO passes | Pass locally, on the real originals |
| Audit artifacts saved (M1A-04) | Done |
| Suspect thresholds and `min_training_rows` confirmed or changed and recorded (M1A-05) | **Recorded as recommendations; awaiting user approval** |
| No Supabase or network access | Network guard saw no attempt; no database or network library loaded |
| Independent review | Not required since 2026-11-29 (PA-08); available if the user requests it |

## 2. Tasks and commits

| Task | Commit | State |
| --- | --- | --- |
| M1A-01 loader, identity | `d302a22` | Locally verified |
| M1A-02 validation, duplicates (also changes the M1A-01 loader) | `05fd552` | Locally verified |
| M1A-03 daily series, gaps, coverage; completes T-DATA | `87513e8` | Locally verified |
| M1A-04 audit | `b9845c3` | Locally verified |
| M1A-05 thresholds and training feasibility | this report; TRD §3 and §5.1 | Recommendations recorded; approval pending |

`096f4b6` is the merge of `master` documentation into the branch. Nothing is merged into `master` from the implementation branch.

**Changed files** (`ml/`): `hydropulse_ml/{__init__,config,identity,loader,stations,validation,daily,feasibility,audit,plots,local_run}.py`, `tests/*`, `audit_stations.json`, `requirements.txt`, `pytest.ini`, `.gitignore`.

**Requirements:** ImplementationPlan M1A-01…05, T-DATA, T-LOCAL, T-RAW-RO; Schema §3.1–3.2, §3.7–3.8; TRD §4, §5.1, §5.2, §5.3.1, §14; AgentRules §2–3.

## 3. How to reproduce

From `D:\Projects\HydroPulse-Claude\ml`:

```powershell
python -m pytest -q -p no:cacheprovider
python -m hydropulse_ml.local_run
```

Environment used: Python 3.14.2, pandas 3.0.0, numpy 2.4.2, matplotlib 3.10.8, pytest 9.0.3.

## 4. Test results

121 passed, 0 failed, 0 skipped.

| Test group | File | Count |
| --- | --- | --- |
| T-DATA | `test_identity.py`, `test_validation.py`, `test_daily.py` | 20 + 31 + 10 |
| Loader and outputs | `test_loader.py` | 24 |
| Audit and feasibility counts | `test_audit.py` | 11 |
| T-LOCAL | `test_local_only.py` | 3 |
| T-RAW-RO (includes the full real-data run) | `test_raw_readonly.py` | 22 |

Further checks outside the suite:

- **Reproducibility:** two full real runs gave byte-identical results in all 39 output files other than the timestamped manifest.
- **Independent re-implementation** (standard library only): station IDs, keys and per-station row counts match for all 929 stations. Quality flags (8,560) and daily medians (25,613 station-days) match exactly on a 28-station sample. The sample has no depth-range flags, so that rule is covered by unit tests only.
- **Raw files:** MD5, size and modification time unchanged.

## 5. Real-data results (all stations)

| Measure | Value |
| --- | --- |
| Source rows | 3,743,521 (2,988,506 + 755,015) |
| Stations | 929; 689 present in 2026 |
| Rows rejected for identity / incomplete | 0 / 0 |
| Hard-invalid | 343 (255 non-numeric, 88 with \|value\| ≥ 1000) |
| Duplicate rows removed | 2,394 |
| Readings after cleaning | 3,740,784 |
| `ok` | 3,461,325 |
| At or above ground | 258,964 (6.9%) |
| Depth > 100 m | 3,505 |
| Jump > 5 m | 14,693 |
| Conflicting duplicate | 2,297 |
| Station-days with a daily level | 908,655 |
| Stations with no valid reading / stale at 2026-11-27 | 1 / 384 |

Zero loader rejections says nothing about measurement validity; the flags above do.

## 6. Bachupally audit (`st_9635c3144c9d`)

### 6.1 Identity and coordinates

- Source key `MEDCHAL|Bachupally|17.5432|78.3802`; one raw spelling; 3,289 + 1,289 rows across the two files.
- No other station shares its coordinates or name. The nearest station is 5.3 km away.
- **Not independently confirmed.** No station list or district boundary is available offline, so `coord_status` stays `unverified`.

### 6.2 Coverage

- 2022-10-19 to 2026-11-27: 1,205 valid days of 1,501 (80%); 99.4% of 2026.
- Longest gaps: **209 days** (2022-11-07 to 2023-06-03), 21 days (June 2024), 14 days (July 2024), 8 days (December 2023).
- Months below 50% coverage: October 2022 to May 2023, and June 2024.
- Prior same-season years (late November ±15 days): 2023, 2024, 2025.
- Flags: 8 readings at or above ground (seven are exactly −1.000 m depth). No jumps, no duplicates, no hard-invalid rows.

### 6.3 The 74.5 m depth

- Latest: 74.545 m on 2026-11-27. Range of daily medians 68.90–83.41 m; median 75.77 m. The latest value is at the 10th percentile (relatively shallow for this station).
- **It is consistent with the station's own history, but the history shows a floor.** 24% of valid days (291) fall in the 0.1 m band 74.53–74.63 m, and only 2.5% of days are shallower. After each recharge the level rises to about 74.54–74.59 m and stays there for weeks (longest 54 consecutive days, August–October 2024).
- Excursions shallower than the band are short and spiky (August 2023; October–November 2024, to 68.9 m).
- 30% of days differ from the previous day by 0.01 m or less.
- Late November 2025 was essentially flat (74.53–74.63 m).
- **The cause can't be determined from these files** (possible instrument limit, installation depth, or aquifer behaviour). No independent measurement is available.

### 6.4 Time alignment

99.96% of Bachupally readings fall on 00/06/12/18 of the recorded clock. Network-wide, 2021–2022 readings fall mostly on **03/09/15/21**, moving to 00/06/12/18 by 2026. The files state no time zone; IST stays an assumption, and the 2021–2023 clock change is unexplained. It barely affects Bachupally.

### 6.5 Observed-window completeness

Of 1,191 cutoffs, 95.2% have at least 10 of 15 valid days **and** a baseline within ±2 days (2023: 86.9%, 2024: 90.2%, 2025: 99.7%, 2026: 100%).

### 6.6 Training rows (counts only; no model was trained)

| | Core lags | With long lags (21, 28) |
| --- | --- | --- |
| Usable rows (all dates) | 939 | 858 |
| First cutoff with 100 training rows | 2023-11-02 | 2023-12-29 |
| First cutoff with 150 training rows | 2024-02-17 | 2024-05-10 |
| First cutoff with 365 training rows | 2025-02-05 | 2025-04-08 |
| Development: Monday cutoffs (from the 150-row date) | 50 (32) | 38 (27) |
| Calibration: Monday cutoffs | **29** | **28** |
| Calibration: range over the seven weekdays | **18–31** | **17–29** |
| Evaluation: Monday cutoffs / non-overlapping windows | 44 / 22 | 44 / 22 |

- The development period starts with **no training rows**, so the development backtest effectively begins in 2024.
- The evaluation gate's minimum of 15 non-overlapping windows is reachable.
- **The interval rule (≥ 30 calibration errors) is likely not met** with weekly Monday cutoffs. TRD doesn't fix the weekday, and the count depends strongly on it.

## 7. Fallback stations

| | Bachupally | Uppal Ghmc | Chengicherla |
| --- | --- | --- | --- |
| Span coverage | 80% | 71% | 73% |
| Longest gap | 209 days (2022–23) | 220 days (2024–25) | 220 days (2024–25) |
| 2026 coverage | 99.4% | 94.6% | 97.0% |
| Observed window passing | 95.2% | 89.0% | 91.3% |
| Core training rows | 939 | 687 | 728 |
| Latest depth | 74.5 m (10th percentile) | 14.3 m (98.8th) | 26.3 m (96th) |
| Prior same-season years | 2023–2025 | 2022, 2023, 2025 | 2022, 2023, 2025 |
| Floor-like plateau | Yes (24% of days) | No | No |

Both fallbacks avoid the plateau but have a long recent gap, fewer rows and too few calibration cutoffs (14–15 by the default anchor). Their 2026 levels are far deeper than earlier years, which also needs checking before use.

## 8. Cleaning threshold evidence and recommendations

| Rule | Evidence | Recommendation |
| --- | --- | --- |
| Source value ≥ 0 | 258,964 readings at 784 stations. 56,242 are exactly +1.000 (458 stations); 165,917 lie between +25 and +35, 159,445 of them in 2021. These look like codes or another quantity, but their meaning is unconfirmed | **Keep** |
| Depth > 100 m | 3,505 readings at 30 stations; no station is mostly above 100 m. At 50 m, 3 stations would be mostly excluded. Bachupally's maximum is 83.4 m | **Keep 100 m** |
| Jump > 5 m vs past-only 24 h median | Absolute deviation: 99th percentile 2.5 m, 99.9th 14.4 m. Flags: 28,127 at 3 m, 14,693 at 5 m (0.43% of eligible), 5,233 at 10 m. None at Bachupally | **Keep 5 m** |
| Sentinel \|value\| ≥ 1000 | 88 rows | **Keep** |
| Duplicate tolerance 0.01 m | All 2,297 conflicting timestamps belong to **one** station, `st_7e3f920ee0df` (Cme Premises, Chinthalbasti), apparently two series under one name and position | **Keep**; mark that station with a quality note and keep it out of the pilot |

Implementation choices the TRD didn't specify (please review): incomplete rows are hard-invalid; one flag per reading, in the order conflicting, ground, depth, jump; jump-flagged readings stay in the trailing reference so a real step is accepted once it dominates; the later file in name order counts as the newer snapshot (the two files don't overlap).

## 9. Decisions (approved 2026-11-29, with the user's conditions in DECISIONS.md)

| ID | Decision | Recommendation |
| --- | --- | --- |
| D1 | M1 station given the 74.5 m floor | Keep Bachupally; show the plateau as a station quality note; in M1B report results with and without plateau periods, as a diagnostic only |
| D2 | Cleaning thresholds (§8) | Confirm all unchanged |
| D3 | `min_training_rows` and long lags | Keep 150. Per TRD, long lags stay (858 rows ≥ 150); M1B decides the feature set on development results only |
| D4 | Calibration sample vs the ≥ 30 interval rule | Fix weekly cutoffs to Monday (the scheduled run day) **before** any error is computed, and accept "no interval" if the count stays below 30. Don't pick a weekday to raise the count |
| D5 | Coordinate verification (needed to map stations in M1C) | Obtain an official station list or district boundary before M1C; until then no station is `plausible` |
| D6 | Conflicting station `st_7e3f920ee0df` | Quality note; exclude from the pilot |
| D7 | `matplotlib` added to `ml/requirements.txt` (already installed; nothing was installed) | Approve |
| D8 | Environment before M1B | Python 3.11 is present but has no packages, and `xgboost` isn't installed. Choose the interpreter, and authorize a virtual environment and installs |

## 10. Known limitations

- Retrospective data: only the latest revision of each file exists.
- The write guard sees Python-level writes only; the before/after check covers the originals independently.
- Only Python 3.14 and pandas 3.0 were exercised.
- Outputs are CSV and JSON; Parquet isn't produced.
- Station statuses and warnings are not computed in M1A.
- The audit counts weekly cutoffs from each period's first day unless stated otherwise (§6.6 gives Monday counts and the weekday range; Monday counts were computed for this report from the audit's daily series, the range is in `audit.json`).
- Candidate stations other than the two fallbacks weren't audited (M2-01).

## 11. Artifacts

In `D:\Projects\HydroPulse-Claude\ml\artifacts\` (Git-ignored, regenerated by the run command):

| Path | Content |
| --- | --- |
| `load_manifest.json` | Inputs, checksums, counts |
| `identity/` | Stations, aliases, spelling summary, rejected rows |
| `validation/` | Summary, hard-invalid rows, flagged readings, conflicting duplicates, per-station quality |
| `daily/` | Daily levels, station statistics, gaps, monthly coverage |
| `audit/threshold_evidence.json` | Network-wide threshold, duplicate and time-alignment evidence |
| `audit/st_9635c3144c9d/` | `audit.json`, `series.png`, daily series, readings, flagged readings, monthly coverage, gaps, window distribution |
| `audit/st_b3c4030ad304/`, `audit/st_caac8ed52447/` | The same for the fallbacks |

## 12. Review

No cross-agent review is assigned (user decision 2026-11-29). If you request one, useful targets are the past-only jump rule, the identity and duplicate rules, T-LOCAL and T-RAW-RO coverage, and the counting rules against TRD §5.2.
