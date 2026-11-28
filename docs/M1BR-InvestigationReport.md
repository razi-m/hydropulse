# HydroPulse: M1B-R investigation and decision report

| | |
| --- | --- |
| **Status** | **Awaiting approval.** No experiment has been implemented or run. No model was trained for this report |
| **Date** | 2026-11-29 |
| **Question** | How could forecasting and early warning be improved after the M1B release gate failed, without weakening the gate or reusing examined evaluation data? |
| **Baseline preserved** | M1B: code `76328d6`, config `04fc7a84a4e67595`, model `mv_23359171571e9576a6eb2b20`, ratio 0.984, **failed** (Appendix B) |
| **New analysis** | Descriptive only, on water levels **up to 2025-12-31**. For 2026, only the number of days with data was counted for candidate stations |
| **External facts** | From web search result listings. **No official dataset page was opened or file downloaded**: the page fetch tool blocked the portal domains |

## 0. Bottom line

1. **The M1B model had no input that carries recharge information**, on a station where persistence is unusually hard to beat. Rainfall is the one promising, obtainable addition. Whether it helps is untested.
2. **No station in the files can meet the 30-error interval rule** with the M1B calibration window (April–December 2025): the maximum anywhere is 29. A calendar-2025 window would allow it for many stations.
3. **The current gate is a weak filter on its own.** At M1B's sample size, a model with no real skill would pass `ratio ≤ 0.95` roughly one time in three (approximation, §11). Keep the threshold and add to it.
4. **A truly untouched test needs future data.** The earliest sound prospective verdict is about **July 2027** without a full monsoon, or about **November 2027** with one.
5. **Early warning may remain unachievable.** Without pumping data there is no basis to promise success. The plan below stops cheaply if rainfall doesn't help.

**Recommended path:** fix the data foundation → set simple benchmarks → one diagnostic test of whether rainfall can matter → pooled XGBoost with past rainfall → one locked test on unexamined stations → prospective shadow forecasting.

## 1. Why the release gate failed

Ranked by how directly the evidence supports each. These are contributing explanations; none is proven to be the cause.

| # | Cause | Evidence (development and calibration, ≤ 2025) | Strength |
| --- | --- | --- | --- |
| 1 | **No recharge driver.** Inputs are past levels and day of year | In June–October cutoffs XGBoost is much worse than persistence: 2.32 vs 1.67 m (development, n=7), 1.10 vs 0.60 m (calibration, n=14). The past 14-day change barely predicts the next (correlation 0.07) | Good, small samples |
| 2 | **Persistence is unusually strong here** | 14-day persistence error 0.21 m when starting on the plateau vs 0.73 m elsewhere (§2) | Good |
| 3 | **Little history** | 166–343 training rows in development, 364–535 in calibration; at most two partly observed monsoons. 3 of 27 development outcomes lie outside the range seen in training, which tree models can't reach | Good |
| 4 | **Telemetry gaps** | 30 of 68 development cutoffs lack a required lag. More than half of started stations stopped reporting in several network-wide spells, including June–July 2024 and 24 June–20 July 2025, at monsoon onset | Good |
| 5 | **Noisy selection** | 27 common cutoffs; 5 of them carry 83% of XGBoost's development error | Good |
| 6 | **Low statistical power** | 22 non-overlapping windows; 90% interval of the ratio 0.81–1.21 | Good |
| 7 | **Shifting behaviour** | Bias −0.19 (development), −0.22 (calibration), +0.08 m (evaluation) | Suggestive |
| 8 | **Pumping and local abstraction** | No data | **Untested hypothesis** |

The 2026 error pattern is deliberately not used here to design anything.

## 2. Bachupally's plateau

| Observation (≤ 2025) | Value |
| --- | --- |
| Share of valid days in 74.53–74.63 m, by month | January–June 0%; July 14%; August 52%; **September 98%**; October 68%; November 46%; December 22% |
| 14-day persistence MAE starting on / off the plateau | 0.206 m (n=256) / 0.733 m (n=518) |
| Densest 0.1 m band, 2023–2025 | 31% of valid days: about the **96th percentile** of stations (median 7.6%) |

- **Effect:** on the plateau "no change" is nearly exact, so a model can only lose or tie there. M1B's diagnostic showed calibration ratios of 6.74 (involved) and 1.06 (others), and **removing plateau cutoffs did not pass the gate in any period**.
- **Cause unknown.** Candidates: sensor or installation limit, casing or outlet level, fracture overflow in hard rock. These files can't separate them. Ask the data publisher for well construction depth, sensor range and datum.
- **Options:** (a) keep Bachupally as the unchanged baseline (G2) and report it in every experiment; (b) treat the band as a censoring bound in a separate pre-registered model; (c) don't use it as a primary release target. **Recommended: (a) and (c).** Never drop plateau periods from official metrics.

## 3. Alternative stations

Screen on 2023–2025 data; thresholds are proposals. The calibration-count threshold and the relaxed screen were set after seeing availability counts; no forecast error was computed for any station.

| Filter (cumulative) | Hyderabad, Ranga Reddy, Medchal | Statewide |
| --- | --- | --- |
| Stations with data to 2025 | 147 | 928 |
| Unshared coordinates, excluding `st_7e3f920ee0df` | 120 | 895 |
| Data from 2023-01-01 or earlier | 44 | 539 |
| 2023–2025 coverage ≥ 80% | **2** | 70 |
| Longest gap ≤ 60 days | 2 | 66 |
| Densest 0.1 m band < 15% | 2 | 62 |
| ≥ 25 April–December 2025 calibration cutoffs | 2 | 39 |
| ≥ 297 days of data present in 2026 | **1** | 28 |

- The one strict pilot-district survivor is **Dandu Mailaram** `st_1eab2b534151` (coverage 80% in 2023–25, 323 days in 2026, densest band 2.5%). Whether it lies inside the intended urban area is unverified.
- **Earlier fallbacks fail this screen:** Uppal Ghmc and Chengicherla have 63–64% coverage, a 220-day gap and 14–16 calibration cutoffs. Gachibowli, Miyapur, Nanakramguda, Vanasthalipuram and Quthbullapur start in 2024.
- **Relaxed screen** (data from September 2024 or earlier, flat-band < 15%, 297+ days in 2026): requiring 2024–25 coverage ≥ 80% leaves 3 pilot-district and 104 statewide stations; ≥ 70% leaves 14 pilot-district stations; ≥ 60% leaves 28.
- Relaxed 70% list: Alwal_2, Autonagar_1, Dandu Mailaram, Fathulaguda, Gachibowli_1, Gudimalkapur_1, Hayathnagar_1, Himayathsagar, Jafarguda (Godumakunta), Kothapet_2, S.R.Nagar, Sahednagar Colony, Shaktinagar Moosapet, Thurkapally Gate. These are **candidates, not qualified stations**: each needs the M1A audit and verified coordinates.

**Calibration window.** April–December 2025 yields at most 29 usable Monday cutoffs for any station with core lags. A calendar-2025 window (target ≤ 2025-12-31) yields ≥ 30 for 279 stations statewide with core lags and 220 with long lags (36 and 27 in the pilot districts); Bachupally would have 42 and 41. For **new** experiments I propose calendar 2025 for calibration and ≤ 2024 for the rolling development backtest, decided from availability only. M1B stays as it is.

## 4. Official rainfall data

Search listings only; **every entry needs verification** (coverage, coordinates, licence, update delay, missing values) before use.

| Source | What the listing shows | Fit | Open questions |
| --- | --- | --- | --- |
| [NWDP: Rainfall telemetry hourly, Telangana SW](https://nwdp.nwic.gov.in/dataset/rainfall-telemetry-hourly-telangana-sw) | CSVs 2021–2025 and 2026–2030; "Other (Open)"; station ID and geography | **Best candidate**: same portal and period as the groundwater files | Coordinates? The [2021–2025 resource page](https://nwdp.nwic.in/dataset/rainfall-telemetry-hourly-telangana-sw/resource/a6587c58-664a-408e-af7b-d9080dd2f432) showed a June 2025 update date, so late 2025 may be missing. Gaps may coincide with groundwater outages |
| [NWDP: CWC rainfall telemetry](https://nwdp.nwic.gov.in/dataset/rainfall-cwc-telemetry-hourly) | Hourly, includes Telangana files | Secondary | Likely river-basin stations; density near wells unknown |
| [NWDP: Rainfall daily IMD, district-wise](https://nwdp.nwic.gov.in/dataset/rainfall-daily-imd) | CSV, updated 20 Nov 2026 | Coarse fallback; the source named in the earlier rainfall decision | Years and columns unknown; one page says "No License Provided", another "Other (Open)" |
| [IMD Pune gridded 0.25° daily](https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html) | Archive from 1901; citation and disclaimer; no formal licence found | Gap filling and long-term normals | A real-time provisional grid is described only by [third-party tool documentation](https://cran.r-universe.dev/imdR/doc/manual.pdf). Needs a NetCDF or binary reader |
| [TGDPS mandal rainfall](https://www.tgdps.telangana.gov.in/mandaldata.jsp?s1=10) | Date-by-date table with Excel export | Verification of single days | No bulk archive found |
| [Telangana Open Data](https://data.telangana.gov.in/search/field_tags/rainfall-384?sort_by=changed&page=0,1&q=search/field_tags/rainfall-384) | Older, partial years | Poor | Not continuous |

No public India-WRIS rainfall API was found.

## 5. Rainfall features

| Feature (all ending at or before the issue time) | Purpose |
| --- | --- |
| Sums over 1, 3, 7, 14, 30, 60, 90 days | Fast and slow recharge |
| Decayed antecedent index with 2–3 decay constants | Compact memory of past rain |
| Lagged weekly blocks (days 0–6, 7–13, 14–27, 28–55) | Delayed response |
| Cumulative season total minus the prior-years' normal | Wet or dry season |
| Days since rain above a threshold; wet-day counts | Soil wetting state |
| Count of missing days per window | Honest missingness |

Rules:

- **No future rainfall.** Rain after the issue time is unknown. Observed rain from the forecast window is leakage, except in the labelled diagnostic R2 (§12).
- **Availability, not event date.** Use a value only if it would have been published by the issue time. Record each product's day boundary and delay; final and real-time products differ.
- **Never zero-fill.** Missing rain is missing; set a minimum completeness per window.
- **Station linking** (nearest gauge, distance cap, optional inverse-distance average) is fixed before any error is seen. It uses source coordinates, which are unverified; this is a model input, not a map claim.
- **Selection on development data only**, with a small feature budget. Dozens of correlated lags on a few hundred rows will overfit.

## 6. Pooled multi-station training

| Advantages | Disadvantages and risks |
| --- | --- |
| Many more rows and recharge events; short-history stations can contribute | Different aquifers respond differently; one model may average them away |
| Can learn rain-to-level response from many wells | Stations share weather, so rows aren't independent; effective sample is far smaller |
| Allows tests on unseen stations | Large or noisy stations can dominate the loss |
| Fewer models to maintain | Absolute depth identifies stations; use changes and relative levels |
| Static features (district, history length, typical amplitude) become usable | Leakage across stations if cutoffs aren't applied to all rows at once |

Safeguards: train rows from **all** stations only with target day ≤ cutoff; predict changes; static attributes computed from prior data only; weight stations equally; apply the **release gate per station** and also report the pooled distribution. The framework already allows pooled model identity, and M2-02 already planned this comparison.

## 7. Model families

| Model | Exogenous rain | Gaps | Can extrapolate | Installed | Assessment |
| --- | --- | --- | --- | --- | --- |
| **XGBoost** | Yes | Native in the library; our rows currently require lags | No | Yes | **Keep as primary.** Best suited to pooled data with many features |
| **LightGBM** | Yes | Native | No | No | **Don't add.** Same family and weaknesses; another model to select from adds chance passes |
| **Linear / transfer-function** (ridge on distributed rain lags plus recession) | Yes | Needs complete windows | Yes | Yes (scikit-learn, SciPy) | **Best challenger.** Few parameters, interpretable, matches how recharge is usually modelled ([example](https://www.tandfonline.com/doi/full/10.1080/02626667.2016.1171325)) |
| **Holt / ETS** (damped trend) | No | Poor without extra work | Trend only | statsmodels absent; a damped trend can be written with NumPy | Benchmark only. No rain, so it can't anticipate onset |
| **SARIMAX** | Yes, but future rain must be avoided or forecast | Handles gaps through the Kalman filter | Yes | No (statsmodels) | **Defer.** Annual season in daily data needs Fourier terms; per-station fitting is fragile with 2–3 years |

**Conflict to resolve:** the confirmed decision says XGBoost is the only trained forecast model. Fitting a ridge or SARIMAX forecast, even to compare, needs your amendment (DR-4).

Benchmarks every candidate must be compared with: persistence (the gate), prior-years' median seasonal change, damped recent change, and same period last year.

## 8. Shorter horizons

| Horizon | Persistence MAE, Bachupally ≤ 2025 (m) | Correlation of past with next change of the same length |
| --- | --- | --- |
| 1 day | 0.077 | −0.19 |
| 3 days | 0.157 | 0.13 |
| 7 days | 0.309 | 0.29 |
| **14 days** | **0.562** | **0.07** |

**Worthwhile only as a secondary diagnostic, at 7 days.** It shows whether skill exists nearer in and fades. It doesn't show that 7 days is forecastable. Costs: less warning time (weekly refresh can consume most of it, §14) and more comparisons. **14 days stays mandatory**; a 7-day result releases nothing without a separate decision.

## 9. Other environmental features

| Feature | Obtainable? | Value for 14 days | Recommendation |
| --- | --- | --- | --- |
| Rainfall | Likely (§4) | Highest | Do first |
| Within-day level range from six-hourly readings | Already in hand | Possible pumping proxy; unproven (Bachupally median within-day spread is 0.01 m) | Cheap development test |
| Temperature / evaporation demand | IMD real-time temperature grid reported at 0.5° (third-party documentation) | Probably mostly seasonal, already partly in day of year | Later |
| CGWB/INGRES extraction assessment | Annual; [compilation listed](https://data.opencity.in/dataset/national-compilation-of-dynamic-ground-water-resources-of-india-2025); finest unit unverified | Static context only | Pooled static feature or none |
| Lithology, land cover, elevation | Not checked | Static; pooled only | Defer |
| Reservoir and municipal supply, tanker demand | Not checked; no daily source identified | Possible demand proxies | Don't assume available |
| Metered pumping | None identified | Would matter most | Treat as unavailable |

## 10. Leakage-safe experimental design

| Rule | Detail |
| --- | --- |
| Separate workstream | New folder, configs, outputs and log under M1B-R. M1B code, artifacts and report are read-only. Never run `m1b_run` into `ml/artifacts/m1b/` again without a different output folder |
| Pre-registration | Committed before any error is computed: station lists, features, grid, benchmarks, metrics, gates, stop rules |
| Data fence | Development loaders refuse rows after the fence date; a test enforces it |
| Splits (new experiments) | Rolling-origin development ≤ 2024-12-31; calibration calendar 2025 (interval only); test sets in §11 |
| Cutoffs | Mondays; train only on targets ≤ cutoff; boundary-crossing cutoffs purged |
| Time-aware inputs | Every input has an "available at" time; normals, scalers, station attributes and references use prior data only |
| Selection | Development only; one primary candidate and at most one challenger advance |
| Comparisons | All methods on identical cutoffs; scored and unscored counts reported per station |
| Multiplicity | Log every configuration and test access; report all stations, passes and failures |
| Reproducibility | Same standards as M1B: hashes, model IDs, pinned versions, no overwrite |
| Verification | Leakage tests including a "poison the future" test: changing data after a cutoff changes nothing |

## 11. Untouched evaluation

**What has been examined**

| Data | Status |
| --- | --- |
| Bachupally 2026 | **Used.** Never again a test set |
| Bachupally 2025 | Used for calibration |
| Uppal Ghmc, Chengicherla 2026 | No model scored, but levels and coverage were discussed in M1A: **exclude from test sets** |
| Other stations' 2026 | Read by M1A cleaning and counts; **no forecast error ever computed**. Same monsoon year as the examined Bachupally data |
| Data after 2026-11-27 | **Doesn't exist yet: untouched** |

**Two tests**

| | T1: locked retrospective | T2: prospective shadow |
| --- | --- | --- |
| Data | 2026 for target stations listed in advance, excluding the three above | Cutoffs after the freeze, as data arrive |
| Opened | **Once**, with one frozen candidate | Continuously, append-only, unpublished |
| Strength | Moderate: regional weather already seen; latest-revision data | Strong: real data vintage |
| Wait | None | 15 non-overlapping windows need about 7 months of cutoffs: freeze mid-December 2026 → about July 2027 at the earliest, assuming no gaps; a full monsoon → about November 2027 |
| Interval | Calibration 2025; needs ≥ 30 errors per station | May use 2026 for calibration once T1 is finished |

After T1, the 2026 data may be used for training the frozen method for T2, never for choosing it.

**Gate.** The existing `≥ 15 windows and ratio ≤ 0.95` stays. With M1B's spread (standard error of the ratio about 0.12, read from its bootstrap interval; normal approximation), a model whose true ratio is 1.00 passes about **34%** of the time at one station. With many stations, some will pass by chance. Proposed **additions**, none weakening the rule (DR-5):

1. The 90% bootstrap interval's upper bound is below 1.00.
2. The model also beats the best simple benchmark.
3. Across target stations, the median ratio and the share passing are reported; a release claim requires the pooled interval (resampled by time block across all stations together) to be below 1.00.

These may mean nothing passes. That is the intended protection.

## 12. Prioritized experiments

Nothing below starts without approval. No expected improvement is claimed.

| Order | Experiment | Why at this position | Stop rule | New dependency |
| --- | --- | --- | --- | --- |
| **R0** | Data foundation: verify rainfall metadata and licence; download; link gauges; freeze station lists; start archiving weekly snapshots | Everything depends on it; archives can't be recreated later | No usable official rain within the distance cap and completeness limit → report and stop rain work | None expected for NWDP CSVs |
| **R1** | Simple benchmarks on pooled development data; early-warning metrics (§14) | Cheap; sets the real bar | — | None |
| **R2** | **Diagnostic only:** add observed rainfall of the forecast window (an oracle) on development data | Cheapest test of whether rain can matter. Never a forecast result | If even with future rain the median station ratio isn't ≤ 0.90 (proposal), stop the rain-driven path | None |
| **R3** | Pooled and per-station XGBoost with **past** rain only | Primary candidate | Development median ratio > 0.95, or no better than best benchmark → don't open T1 | None |
| **R4** | Ridge / transfer-function challenger on identical cutoffs | Tests whether extrapolation and structure beat trees | Kept only if clearly better in development | None; needs DR-4 |
| **R5** | Event-oriented output: quantile or exceedance forecasts with a development-chosen alert threshold | Only if R3/R4 show skill; point forecasts pull toward the average and under-call extremes | No lead-time gain over benchmarks → stop | None; changes the decision rule, needs approval |
| **R6** | T1, once | Confirmation | Result stands, pass or fail | None |
| **R7** | T2 shadow forecasting | Real evidence | Pre-set end date | None |
| Side tests | 7-day diagnostic; within-day range feature | Cheap, secondary | Development only | None |
| Not recommended now | LightGBM, SARIMAX, ETS beyond a benchmark, deep learning, satellite storage products | Add choices or complexity without addressing the missing driver | — | — |

**Trade-off:** testing one candidate and one challenger gives up some chance of finding a better model in exchange for a result that can be believed.

## 13. Limits without pumping data

- Pumping can move a hard-rock well by metres in days. Without records it appears as unexplained error, and a change in nearby use (a new borewell, a supply cut, tanker extraction) can't be anticipated.
- Rain-based models can follow seasonal recharge and recession better than abrupt abstraction. Urban recharge also depends on drainage, leaks and sealed surfaces, none observed.
- A piezometer describes its surroundings, not a society's borewell.
- Skill is likely to differ widely between stations; some may never pass.
- Longer or denser history may help but can't recover a missing cause.
- Published studies note that abstraction records are commonly missing ([North Gujarat preprint](https://egusphere.copernicus.org/preprints/2026/egusphere-2026-3346/egusphere-2026-3346.pdf), seen in a search summary, not peer reviewed) and that skill falls with lead time while persistence stays demanding ([Swiss ensemble study](https://nhess.copernicus.org/articles/26/6199/2026/), alluvial aquifers, so not directly comparable).

**Possible non-model signal:** a rule on cumulative seasonal rainfall deficit could flag dry seasons earlier than any 14-day forecast. It would be a different product claim, needs its own evaluation and a scope decision.

## 14. Measuring early-warning lead time

M1B's warning evaluation couldn't measure this: no forecast was available, and the measured trigger first fired 14 days after each 2026 event's first cutoff.

| Element | Definition (proposal) |
| --- | --- |
| Event | An episode starting the first day the measured rule becomes unusual; days within 14 of each other merge. Defined without any model |
| Alert | A forecast Watch using only information available at its issue time |
| Match | The first alert in the 28 days before onset whose target window overlaps the episode; each alert matches at most one episode |
| Lead | Onset day minus alert issue day. Positive means earlier than measurement alone. Natural ceiling about 14 days |
| **Operational lead** | Counted from when the alert could really be issued: data delay plus refresh schedule. A weekly refresh can cost up to 7 days |
| Detection | Share of episodes with lead ≥ 1 day and ≥ 7 days; misses count as zero |
| Burden | False alerts per station-year; false-alarm ratio; days under alert |
| Baselines | Measured trigger (lead 0), damped recent change, seasonal climatology |
| Fair comparison | Equal false-alert rate; threshold fixed in development |
| Resolution | Evaluate with daily issue dates and with the weekly operational schedule |
| Gaps | Episodes with unobservable onset are reported separately |
| Uncertainty | Resample by season-time blocks across stations |
| Success | More episodes warned ≥ 7 days ahead than every baseline at no greater false-alert rate, **in addition to** the MAE gate (proposal) |

**Sample size:** in 2025 only 4 pilot-district stations had enough history for at least 180 eligible days, with 14 episodes (about 5.4 per station-year). Estimating a detection rate within about ±0.15 needs roughly 40 **independent** episodes at worst; nearby stations share weather, so more are needed. 2026 and later offer more eligible stations.

## 15. Backend work that doesn't need a successful model

These can show measured data honestly. **Each needs your authorization**, and several need a dependency amendment because the plan currently places them after other gates or contracts.

| Task | Without a passing forecast? | Blocked by | Database |
| --- | --- | --- | --- |
| M1C-00 download folder and snapshot rules | Yes | Your approval ([requirements](M1C-PreparationRequirements.md)) | No |
| M1C-02 part: fetch, checksum, immutable snapshot archive | Yes; also feeds T2 | M1C-00; network authorization | No |
| M1C-02 part: fingerprint, lock logic, batch gates, `--dry-run` | Yes | CT-01 per plan | No |
| M1C-02 part: observed-only status and evidence producer, "Outlook unavailable" | Yes | CT-03, CT-05 | No |
| Database publish, T-PUB-B, T-R06-B, T-R07 integration | Yes | M1C-01 and **credential rotation** | Yes |
| M1C-07a offline export | Yes | CT-02, CT-04 | No |
| S-05 runbook | Yes | M1C-02 | No |
| M2-01 station qualification; coordinate evidence | Yes; overlaps R0 | Plan places it after M1C | No |
| M2-10 measured-data borewell stress level | Yes | M2-01 | No |
| M2-11a action catalog and Python evaluator | Yes | M2-10, CT-07 | No for evaluator |
| M2-06a exploitation data verification | Yes | CT-08 for ingestion | No |

**Recommended first:** M1C-00 and the snapshot archive, then coordinate evidence.

## 16. Decisions for approval

| ID | Decision | Recommendation |
| --- | --- | --- |
| DR-1 | Open M1B-R as a separate, Claude-only workstream, limited at first to R0–R2 | Approve R0–R2 only; review before R3 |
| DR-2 | Permit official rainfall downloads (NWDP first), after verifying terms | Approve; this amends the earlier "rainfall after the model is validated" and "same historical test dates" decision |
| DR-3 | New splits: development ≤ 2024, calibration 2025, tests T1 and T2; pooled training allowed | Approve |
| DR-4 | Allow linear/transfer-function challengers and benchmarks despite "XGBoost is the only trained forecast model" | Approve for research only; releasing one needs a further decision |
| DR-5 | Add the stricter conditions of §11 for new releases | Approve |
| DR-6 | May a T1 pass be published as "retrospective holdout", or only after T2? | **Wait for T2.** Faster display trades away the strongest evidence |
| DR-7 | Start weekly snapshot archiving now (M1C-00 plus fetch part of M1C-02) | Approve separately from M1C |
| DR-8 | Ask the publisher about the plateau, coordinates and station metadata (you send it) | Do it; it's free of leakage |

**If nothing passes:** the product shows measured levels and unusual measured declines, states that no reliable forecast exists, and keeps shadow-testing. That wouldn't meet the intended early-warning capability, and it should be said openly.

## Appendix A: method and limits of this investigation

- Inputs: M1A daily series and station list, M1B development and calibration backtests, read-only. Temporary scripts outside the repository; no application code changed, nothing installed.
- The screen used the existing measured-data Watch rule on 2025 data to count episodes. No forecasting model was fitted or scored.
- Numbers are exploratory and haven't been unit tested or independently reproduced.
- Search summaries can be wrong or outdated. §4, §9 and the literature remarks need primary verification.

## Appendix B: preserved M1B artifacts (SHA-256, 2026-11-29)

These files are Git-ignored and exist only in `D:\Projects\HydroPulse-Claude\ml\artifacts\`. A backup copy is recommended.

```text
97e596dd01d972771052b4536aaf647a7882d97f340195772da4ed98a551c526  m1b/backtest.png
b5281f3ef7f85b0896ae962513908b593be41657365b0187e7c0aacb081c7c28  m1b/backtest_calibration.csv
fa3ce8c6d907fc221e7afeebede9d93addddda3a8560f21c5670c73738be0330  m1b/backtest_development.csv
d555045cbfd364c2d1932104ddfd8586dbbfdb0657e3d4309f5afe718e8b1adc  m1b/backtest_evaluation.csv
c0efaff3ea5c4656cb1a2ad64fa0a008f53da7d78dffaa73982be175d9cdb7e5  m1b/frozen_configuration.json
72d3aec86318ba0e69b2a083bb6ea7c7537b8a2c322fffe7f4aea15ad3e13efe  m1b/models/mv_23359171571e9576a6eb2b20/model.json
e9f5a44901257aa5448f8923b20f954436ace627248c761539eec79bedb866ef  m1b/models/mv_23359171571e9576a6eb2b20/model_version.json
72d3aec86318ba0e69b2a083bb6ea7c7537b8a2c322fffe7f4aea15ad3e13efe  m1b/models/mv_a761ab1b222904064cd7a036/model.json
29427bf353e5e5273a02e95357bcddb5edf9b4d6dadefe80ec932376b827bce9  m1b/models/mv_a761ab1b222904064cd7a036/model_version.json
67c1637f367127d754b91bee021804ddc644aef3f99dd052f01c8e35262f8074  m1b/report.json
65f75c2ddc21ad484a1e7dbac9f2cdbca7c3fc4dec8b23c8804cf8a4b6bf142f  m1b/warning_evaluation.csv
a83da31921e6d549f4c903a6d67d25016708cdf027b4d75a85647695429fb488  m1b_evaluation_log.json
```
