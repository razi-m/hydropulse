# HydroPulse: M1B evaluation report (Bachupally, 14-day groundwater forecast)

| | |
| --- | --- |
| **Status** | **At the M1B gate; awaiting the user's decision.** Not approved, not integrated into `master`. M1C not started |
| **Model release gate** | **Failed.** XGBoost error / persistence error = **0.984** on the 2026 evaluation period; at most 0.95 was required. No forecast is issued |
| **Code** | `claude/implementation` at `76328d6` |
| **Station** | Bachupally `st_9635c3144c9d` (`MEDCHAL\|Bachupally\|17.5432\|78.3802`) |
| **Data** | Official NWDP Telangana six-hourly files: `gwl_2021_2025.csv` (MD5 `ca275a7216f9fe97540a31d311511f88`), `gwl_2026_2030.csv` (MD5 `6e2e70cf6688fe2b41340b1e53908b23`); latest day 2026-11-27 |
| **Nature of results** | Retrospective, on latest-revision data. Local run; no network, database or credentials |
| **Verification** | By the implementer only. No independent review (removed by PA-08) |

## 1. Summary

- XGBoost was **1.6% better than persistence** ("the level won't change") on 2026. The 90% interval of the error ratio is **0.81 to 1.21**, so these data don't show a difference between the two.
- It was **worse than persistence** in development (ratio 1.055) and much worse in calibration (1.705). None of the 24 candidate configurations beat persistence in development.
- The **forecast interval is unavailable**: 28 calibration errors, 30 required.
- The **measured-decline Watch** works on this station. The **forecast Watch** is unavailable, so there is no early warning: in all four unusual-decline events of 2026, the measured trigger first fired 14 days after the event's first cutoff.
- A failed gate is a valid outcome under TRD §5.2. Bachupally falls back to **observed-only**; no accuracy is claimed.

## 2. Gate criteria (ImplementationPlan §1)

| Criterion | Result |
| --- | --- |
| T-ML, including R04 boundary and leakage tests | Pass locally (§9) |
| Weekly cutoffs on Mondays (D4) | Applied; checked on all three periods |
| Plateau results as diagnostic only (D1) | §6; official metrics use every scored cutoff |
| Evaluation report with model ID | This report; `mv_23359171571e9576a6eb2b20` |
| Results reviewed with the user | **Pending** |

## 3. Method

| Item | As run (`ml/model_config.json`) |
| --- | --- |
| Target | Daily median depth at t0 + 14 minus depth at t0. Positive means the water level fell |
| Periods | Development: cutoff ≥ 2023-01-01, target ≤ 2025-03-31. Calibration: cutoff ≥ 2025-04-01, target ≤ 2025-12-31. Evaluation: cutoff ≥ 2026-01-01, target ≤ 2026-11-27. Boundary-crossing cutoffs purged |
| Training at each cutoff | Rows with target day ≤ cutoff; at least 150 (D3) |
| Features | Core lags 0, 1, 2, 3, 7, 14; long set adds 21, 28; 7- and 14-day changes; day-of-year sin/cos; days since previous valid day. Missing values are never filled |
| Grid (24) | Feature set core/long × depth 2/3/4 × learning rate 0.03/0.1 × 100/300 trees; seed 42, one thread |
| Order | Select on development only → freeze → calibration → evaluation → latest outlook |
| Release gate | ≥ 15 non-overlapping windows and ratio ≤ 0.95; 14-day block bootstrap (10,000 replicates, 90%) |
| Interval | P10–P90 of calibration errors; needs ≥ 30 errors and 70–90% evaluation coverage |

The configuration was committed (`39e1691`, 2026-11-29 01:02 IST) before the first logged evaluation (01:04 IST). It wasn't changed afterwards; all logged runs share config hash `04fc7a84a4e67595`.

## 4. Model selection (development only)

Chosen: **long feature set, depth 4, 100 trees, learning rate 0.03**, by lowest MAE on the 27 cutoffs every candidate could score (2024-09-16 to 2025-03-17).

| | MAE on the 27 common cutoffs (m) |
| --- | --- |
| Persistence | **1.019** |
| Chosen configuration | 1.075 |
| Best core-lag configuration (depth 2, 100 trees, 0.03) | 1.156 |
| Range over all 24 candidates | 1.075–1.207 |

- The best core configuration scores 1.034 m over its own 32 cutoffs. That figure covers more cutoffs and isn't comparable with 1.075 m.
- Selection rests on a short window that includes the sharp October–November 2024 excursions (to 68.9 m), where the largest errors occur. It is weak evidence for any one configuration.

## 5. Backtest results

### 5.1 Against persistence

| | Development | Calibration | **Evaluation** |
| --- | --- | --- | --- |
| Monday cutoffs | 68 | 35 | **45** |
| Scored | 27 | 28 | **44** |
| Not scored: missing lags | 30 | 7 | 1 |
| Not scored: fewer than 150 training rows | 11 | 0 | 0 |
| Non-overlapping 14-day windows | 14 | 15 | **22** |
| First–last scored cutoff | 2024-09-16 – 2025-03-17 | 2025-04-07 – 2025-12-15 | 2026-01-05 – 2026-11-09 |
| MAE XGBoost (m) | 1.075 | 0.797 | **0.488** |
| MAE persistence (m) | 1.019 | 0.468 | **0.496** |
| Ratio (below 1 favours XGBoost) | 1.055 | 1.705 | **0.984** |
| Bias, predicted − actual (m) | −0.193 | −0.218 | +0.081 |
| Implausible predictions | 0 | 0 | 0 |

### 5.2 Against the same period last year

Only cutoffs where last year's change exists; all three methods on that same subset.

| Period (cutoffs) | Last year (m) | XGBoost (m) | Persistence (m) |
| --- | --- | --- | --- |
| Development (20) | 0.909 | 1.114 | 1.044 |
| Calibration (17) | 1.221 | 0.759 | 0.330 |
| **Evaluation (42)** | **0.570** | **0.496** | **0.502** |

### 5.3 Release gate

| | |
| --- | --- |
| Outcome | **Failed**: "Did not beat persistence by the required margin (ratio 0.984, gate 0.95)" |
| Ratio, skill | 0.984, 0.016 |
| 90% bootstrap interval of the ratio | 0.812 – 1.207 |
| Window requirement | Met (22 ≥ 15) |
| Flagged for review (near-zero persistence error) | No |

Plot (local artifact, not committed): `D:\Projects\HydroPulse-Claude\ml\artifacts\m1b\backtest.png`. It shows XGBoost lagging the mid-2026 recharge.

### 5.4 Prediction interval

| | |
| --- | --- |
| Available | **No** |
| Reason | "Only 28 eligible calibration errors (minimum 30)" |
| Evaluation coverage | Not computed |
| Error quantiles for later use (`error_quantiles`) | None, because the gate failed |

M1A counted 29 Monday calibration cutoffs for core lags; the selected long-lag set leaves 28. Neither reaches 30. Cutoffs and the threshold were not changed (D4).

## 6. Plateau diagnostic (D1; diagnostic only)

A cutoff is "involved" if the level at the cutoff or at the target lies in 74.53–74.63 m. The split uses the target level, so it couldn't be applied when forecasting.

| Period | Subset | Cutoffs | MAE XGBoost | MAE persistence | Ratio |
| --- | --- | --- | --- | --- | --- |
| Development | All (official) | 27 | 1.075 | 1.019 | 1.055 |
| | Involved | 10 | 1.659 | 1.527 | 1.087 |
| | Without | 17 | 0.732 | 0.720 | 1.016 |
| Calibration | All (official) | 28 | 0.797 | 0.468 | 1.705 |
| | Involved | 11 | 0.909 | 0.135 | 6.739 |
| | Without | 17 | 0.725 | 0.683 | 1.061 |
| Evaluation | All (official) | 44 | 0.488 | 0.496 | **0.984** |
| | Involved | 4 | 0.491 | 0.392 | 1.254 |
| | Without | 40 | 0.488 | 0.506 | 0.963 |

The plateau explains most of the calibration gap: flat stretches make persistence nearly exact. **Removing plateau cutoffs would still not pass the gate in any period.**

## 7. Warnings

### 7.1 Historical warning evaluation (2026)

| Measure | Result |
| --- | --- |
| Cutoffs evaluated / without an eligible seasonal reference | 45 / 0 |
| Cutoffs followed by a realised unusual decline | 10, in 4 events |
| Forecast Watch unavailable | **45 of 45** (gate failed) |
| Hits, false alarms, misses, correct quiet | 0, 0, 0, 0 |
| Precision, recall | Undefined |
| Events without a forecast | 10 cutoffs |
| Measured trigger unusual at the cutoff | 10 of 45 cutoffs; 3 of them also precede a further unusual decline |

| Event (cutoffs) | Measured trigger first unusual | Days after first cutoff | Forecast lead |
| --- | --- | --- | --- |
| 04-27 – 05-18 | 05-11 | 14 | None |
| 07-06 – 07-13 | 07-20 | 14 | None |
| 08-31 | 09-14 | 14 | None |
| 09-28 – 10-12 | 10-12 | 14 | None |

The measured trigger looks back 14 days, so this delay follows from its definition. It reports a decline after it happens.

### 7.2 Latest warning (issue day = latest data day, 2026-11-27)

| Field | Value |
| --- | --- |
| Outlook | **Unavailable** (gate reason); no predicted value or interval |
| Status | `no_unusual_decline`: "No unusual measured decline · Outlook unavailable" |
| Measured change | −1.288 m over 14 days (water rose): 75.833 m on 11-13 → 74.545 m |
| Seasonal percentile | 0, against 90 values from 3 prior years |
| Window | 15 of 15 valid days; 0 missing in 28 days |
| Evidence | Observed 100 (High); forecast none |
| Action | "No action needed now. Keep monitoring." |

The latest rise returns the level to the plateau of unknown cause (§10). The High evidence score reflects fresh and complete data, not confidence in what the level means.

## 8. Rule and threshold analyses (ImplementationPlan §5b)

| Decision | Evidence | Recommendation |
| --- | --- | --- |
| Observed completeness, 10 of 15 days | M1A: 95.2% of cutoffs pass both completeness and baseline. M1B, over 1,205 valid days: 55 fail completeness, 14 lack a baseline | Keep |
| Seasonal reference, ≥ 2 years and ≥ 10 values | Unavailable for lack of years on 581 of 1,205 days; eligible days start in October–November 2024 and then only from June 2025. Reference size when eligible: min 12, quartiles 48.5 / 57 / 60, max 92 | Keep |
| Minimum decline, 0.10 m | Within-day standard deviation: median 0.010 m, P90 0.036 m. 23% of 14-day changes are below 0.10 m. The rule rejects 10 of 124 days at or above P90 | Keep: about 10 times the median within-day spread |
| Severity bands and small-sample cap | 114 unusual days; the cap lowers 47. Bands 1/2/3 go from 10/22/82 uncapped to 11/68/35 | Keep the cap. Band counts show that "P99" on about 60 overlapping values isn't a fine distinction |
| Evidence weights | 45 cutoffs score 96–100; no band changes under ±0.1 | **Not informative yet.** Scored at issue age 0; forecast weights untested (no forecast); ranking can't be measured with one station. Revisit in M2 |
| Interval reliability | §5.4 | Keep the rule; no interval |
| Release gate | §5.3 | Keep; failed result recorded |

Of 1,205 valid days, the measured trigger was unavailable on 650, normal on 441 and unusual on 114.

## 9. Tests, model identity and reproducibility

### 9.1 Tests

**237 passed**, 0 failed, on the final tree (Python 3.11.9), including the real-data M1A and M1B tests.

| File | Tests | File | Tests |
| --- | --- | --- | --- |
| `test_ml_forecast.py` | 42 | `test_validation.py` | 31 |
| `test_ml_warnings.py` | 63 | `test_loader.py` | 24 |
| `test_ml_run.py` | 10 | `test_raw_readonly.py` | 22 |
| `test_identity.py` | 20 | `test_audit.py` | 12 |
| `test_daily.py` | 10 | `test_local_only.py` | 3 |

T-ML covers leakage at every cutoff, purged boundaries, period isolation of selection, interval and gate, every decision-table row, percentile ties and year wrap, evidence formulas, rounding and ranking ties, near-zero persistence, same-inputs reproducibility, and local-only and raw-read-only guards on the M1B run. Commits are grouped by task; the full suite ran on the final tree, not on each intermediate commit.

**Separate check (standard library only):** targets and last-year changes match the audited daily series within its 3-decimal rounding; MAE, ratios, bias, last-year subsets and non-overlap counts match the report. XGBoost predictions weren't re-implemented, and the bootstrap interval wasn't recomputed.

### 9.2 Model version

| Field | Value |
| --- | --- |
| ID | `mv_23359171571e9576a6eb2b20` |
| Training | 858 rows to 2026-11-27, single station |
| Versions | `clean-v1`, `features-v1`, `model-v1`; seed 42 |
| Code | `76328d6a33d8c9e813adee63285e081d840d765b` |
| Model file SHA-256 | `72d3aec86318ba0e69b2a083bb6ea7c7537b8a2c322fffe7f4aea15ad3e13efe` |
| Environment | xgboost 3.2.0, pandas 3.1.1, numpy 2.4.6, scikit-learn 1.9.1 (`ml/requirements.lock.txt`) |

The model is stored because every trained model gets a version; it **does not serve forecasts**.

### 9.3 Reproducibility

```powershell
cd D:\Projects\HydroPulse-Claude\ml
.venv\Scripts\python -m hydropulse_ml.m1b_run
.venv\Scripts\python -m pytest -q -p no:cacheprovider
```

- A repeated official run gave byte-identical output files. The test suite reruns M1B and requires the same report.
- Raw files unchanged (MD5 checked).
- Outputs: `ml/artifacts/m1b/` (report JSON, frozen configuration, backtest and warning CSVs, plot, model).

### 9.4 Change made after the first official run

The latest warning's decision-table `label` was overwritten by the text "local evaluation output; not published". Commit `76328d6` moved that text to `output_note`, added a test, and the run was repeated.

- **Changed:** warning `label` and `output_note`, code version, model ID (code version is part of the identity; the earlier ID was `mv_a761ab1b222904064cd7a036`) and the outlook's reference to it.
- **Unchanged:** every metric, CSV, plot, model file bytes and configuration hash. `evaluation_reused` is false.

## 10. Limitations

- **One station, one evaluation year.** Nothing here generalizes to Hyderabad.
- **Plateau near 74.55 m** (24% of valid days), cause unknown.
- **Gaps:** a 209-day gap in 2022–23 and shorter ones leave 41 of 68 development cutoffs unscored.
- **Overlap:** weekly 14-day targets are autocorrelated.
- **Latest-revision data:** earlier file versions don't exist, so past availability can't be reproduced.
- **Time zone** assumed IST; **coordinates** unverified, so the station can't be mapped yet (D5).
- **No rainfall input** (outside the MVP).

### Implementation choices where the TRD is silent

| Choice | Effect |
| --- | --- |
| "Days since previous valid day" is always 1, because lag 1 is required | The feature carries no information |
| Candidates compared on common cutoffs; ties go to the simpler one | Avoids favouring a set that scores easier cutoffs |
| Seasonal windows wrapping New Year count toward the earlier year; the instance before the first data year is included | Fixed before any real M1B computation |
| Lead time searches the measured trigger up to 14 days after an event ends | Affects reporting only |
| Evidence age counted in whole days from t0 to issue day | The latest run has age 0 |

## 11. Decisions for you

| ID | Decision | Recommendation |
| --- | --- | --- |
| **G1** | Approve the M1B gate as completed with a failed model release gate, and authorize merging `claude/implementation` (`76328d6`) into `master` | Approve; observed-only applies |
| **G2** | Station (D1) | **Keep Bachupally**, observed-only. A failed forecast gate alone doesn't show the station is unsuitable for measured-decline warnings. If you prefer to switch, Chengicherla `st_caac8ed52447` is slightly stronger than Uppal Ghmc `st_b3c4030ad304` on 2026 coverage (97.0% vs 94.6%), core training rows (728 vs 687) and window pass rate (91.3% vs 89.0%). Both have a 220-day gap and 14–15 calibration cutoffs, so neither gets an interval. Neither was model-tested. Switching after seeing these results must be disclosed |
| **G3** | Model changes | **None now.** The 2026 period has been seen; any change must be labelled "re-used after configuration change", and trying variants until one passes would make the gate meaningless. Revisit with new data, or in M2 (pooled training, development period only) and M4 (rainfall) |
| **G4** | Interval | Stays unavailable; keep the 30-error minimum |
| **G5** | Contracts CT-03 and CT-05 | Still `draft`. The plan's findings register wanted CT-03 resolved before M1B-05; it wasn't, and M1B-05 was built from TRD §5.3–5.4. Producer proposals are in TRD §15.1; they need Codex's agreement and your approval before M1C |
| **G6** | Before M1C | Choose a coordinate verification source (D5); rotate the shared credentials before any database access; approve M1C-00 |
| **G7** | Codex's frontend adoption (`1dac2e3`) | Decide on its proposed FE task and map-stack changes. Its ward figures are illustrative and must not appear as real forecasts or accuracy |
