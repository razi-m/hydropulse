# HydroPulse: M1B-R completion report (data foundation, development study, backend preparation)

| | |
| --- | --- |
| **Status** | Authorized scope carried out; **stopped before any locked evaluation or release**. Nothing committed or merged |
| **Date** | 2026-11-29 |
| **Original M1B** | Unchanged: ratio 0.984, release gate **failed**. Nothing here changes that result |
| **Evidence class** | Experimental, development data only (targets ≤ 2024-12-31), retrospective, latest-revision data |
| **Verified by** | The implementer only |

## Headline

- **Past rainfall adds no meaningful skill.** It improved the pooled error by 0.7% (90% interval 0.984–1.000) over the same model without it, and was slightly worse on important declines.
- **Rain observed during the forecast window would matter** (diagnostic upper bound): about 9% lower pooled error than with past rain.
- **A simple seasonal benchmark is hard to beat.** The median of past years' change for the season meets the current gate’s ratio (≤ 0.95 against persistence) at **about two-thirds of stations** (66–68%, by station set). The best model ties it.
- **No candidate justifies the locked test.** Recommendation: don't open it, and release nothing.

## A. Rainfall acquisition and verification

All files are in `D:\Projects\HydroPulse-Data\rainfall\`, each with a manifest (source URL, resource ID, acquisition time, publisher change date, MD5, SHA-256, size, coverage).

| Source | Acquired | Integrity | Licence | Verdict |
| --- | --- | --- | --- | --- |
| NWDP Telangana SW, hourly telemetry (priority 1) | 2023-05-30 – 2026-11-27, 109,653 rows, 38 stations | Publisher MD5 matched | "Other (Open)" | **Unusable** |
| NWDP CWC, hourly telemetry (2) | 2014–2026 Telangana files, 25,165 rows, 26 stations | Publisher MD5 matched | "Other (Open)" | **Unusable for Hyderabad** |
| NWDP IMD district daily (3) | 2026-08-19 – 2026-11-27 (100 days), 33 Telangana districts | Publisher MD5 matched | **None stated** | Useful only from now on |
| IMD Pune gridded 0.25° daily (4) | Years 2021–2025 | Exact published layout; **no publisher checksum** | Citation requested (Pai et al. 2014), liability disclaimer, no formal licence | **Used** |
| Telangana mandal rainfall, TGDPS (5) | Not acquired | — | Not found | Date-by-date pages only |

### Verification detail

| Check | Telangana SW | CWC | IMD gridded |
| --- | --- | --- | --- |
| Units | Header says mm per hour; values contradict it | mm per hour | mm per day |
| Timestamps | No time zone stated | No time zone stated | One grid per date; day boundary **not stated** on the download page |
| Location | Names and coordinates, no station code; **no station in Hyderabad, Ranga Reddy or Medchal** | 5 stations lack coordinates; one in Ranga Reddy, ending 2021 | 0.25° cells (about 27 km); 171 cells cover the groundwater stations, 15 in the pilot districts |
| Missing data | **No zero value anywhere**: dry and missing can't be told apart. Rows are about 10% of the hours | Stations reporting fell from 24 (2020) to 7 (2026) | −999 means no data; 0.6% of station cells; one cell mostly missing |
| Quality | 15 of 38 stations have a median above 100 "mm"; 64,022 rows above 100; 25 negative; 6,772 exact and 1,047 conflicting duplicates | 1,321 rows above 100 mm per hour; 4 negative | 0–410.6 mm; 88% of rain in June–October; pilot-cell annual median 800–1,150 mm |

Further notes:

- IMD district data lists Hyderabad and Rangareddy but **no Medchal-Malkajgiri entry**. This version holds only 100 days, so archive it weekly.
- A real-time IMD daily grid endpoint returned a file of the expected size for one test date. Its page describes a satellite–gauge merge, so it may differ from the archive used here. **Not archived or validated.**
- Source pages: [Telangana SW](https://nwdp.nwic.gov.in/dataset/rainfall-telemetry-hourly-telangana-sw), [CWC](https://nwdp.nwic.gov.in/dataset/rainfall-cwc-telemetry-hourly), [IMD district](https://nwdp.nwic.gov.in/dataset/rainfall-daily-imd), [IMD gridded](https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_Bin.html), [TGDPS](https://tgdps.telangana.gov.in/mandaldata.jsp?s1=10).
- The portals timed out for periods of the night and then recovered. Downloads retry and resume.

### Manual download, if automation fails

1. Open the dataset page and download the CSV.
2. From `D:\Projects\HydroPulse-Claude` run:
   `ml\.venv\Scripts\python -m backend.pipeline.collect import <dataset> <file> --resource-id <id> --url <download URL> --publisher-md5 <hash shown by the portal> --licence "Other (Open)"`
   where `<dataset>` is `groundwater`, `rainfall-telangana`, `rainfall-cwc` or `rainfall-imd`.
3. TGDPS: open the district page, choose a date, use "Export to Excel". The collector has no import type for it yet.

## B. Station eligibility (development data ≤ 2024)

Pool rule (set before the run): unshared coordinates, ≥ 365 valid days, flat share < 0.5, ≥ 40 scorable development cutoffs.

| Step (cumulative) | Stations |
| --- | --- |
| With data to 2024 | 928 |
| Unshared coordinates, excluding `st_7e3f920ee0df` | 895 |
| ≥ 365 valid days | 540 |
| Flat share < 0.5 | 526 |
| ≥ 40 development cutoffs (**training pool**) | **333** |
| of which in the three pilot districts | **15** (13 are `TSGWD_*` keys with no 2026 data) |

- Most urban stations start in 2024, so they can't contribute development history. **Bachupally is outside the pool** (37 cutoffs, 40 needed) and therefore has no M1B-R development result.
- The target rule as first written required pool membership and yields **no station**. A pooled model doesn't need that, so I propose dropping only that condition (**changed after seeing the counts**; needs approval). Remaining rule: pilot district, unshared, ≥ 30 calibration cutoffs in 2025, ≥ 297 days present in 2026, flat band < 15%; excluding Bachupally, Uppal Ghmc and Chengicherla.

| Proposed test station | ID | Valid days ≤ 2024 | 2025 cutoffs | 2026 days |
| --- | --- | --- | --- | --- |
| Alwal_2 | `st_0e7679ab424b` | 250 | 34 | 301 |
| Bollaram/ Alwal | `st_52f1a4697399` | 187 | 32 | 320 |
| Dandu Mailaram | `st_1eab2b534151` | 628 | 36 | 323 |
| Fathulaguda | `st_1d9dab0ff00b` | 166 | 40 | 306 |
| Gachibowli_1 | `st_b2249c329abc` | 180 | 38 | 326 |
| Hayathnagar_1 | `st_ec426863af05` | 179 | 33 | 324 |
| Himayathsagar | `st_31fa9cd9b0fe` | 519 | 31 | 320 |
| Jafarguda (Godumakunta) | `st_96aec5ea315b` | 352 | 40 | 324 |
| Kothapet_2 | `st_7d4a77b1af73` | 243 | 36 | 321 |
| Nanakramguda_1 | `st_16660a71b89d` | 142 | 31 | 325 |
| Quthbullapur_1 | `st_f475154add68` | 105 | 32 | 325 |
| Sahednagar Colony | `st_6dcf11ac3218` | 294 | 33 | 322 |
| Shaktinagar Moosapet | `st_202cffa57d94` | 219 | 36 | 306 |
| Thurkapally Gate | `st_0fad4be788f5` | 259 | 35 | 297 |
| Vanasthalipuram_1 | `st_d80cb1bd64de` | 104 | 37 | 323 |

Counts come from `eligibility.csv`; calibration counts use level lags 0, 1, 3, 7, 14 and the target. None of these is a qualified or mapped station: coordinates are unverified and no M1A-style audit has been done.

## C. Bachupally plateau (data ≤ 2025; IMD cell 17.50 N, 78.50 E)

| Year | First – last day in the 74.53–74.63 m band | Days (longest run) | Rain 1 June to first band day | Rain June–October | Days shallower than the band |
| --- | --- | --- | --- | --- | --- |
| 2023 | 07-22 – 10-19 | 86 (45) | 257 mm | 660 mm | 2 |
| 2024 | 08-25 – 12-07 | 78 (54) | 453 mm | 755 mm | 27 |
| 2025 | 08-20 – 12-12 | 103 (36) | 497 mm | 920 mm | 1 |

- 30.5% of valid days are in the band, 3.4% shallower, 66.1% deeper.
- In the band, the median day-to-day change is 4 mm; readings per day and quality flags look normal. It isn't a frozen single value.
- Onset varies (late July to late August) at different rainfall totals, so a fixed rainfall trigger isn't evident.
- Excursions above the band cluster in October–November 2024, without unusually high recent rain (median 30-day total 55 mm on those days vs 172 mm on band days).
- Of 806 stations with a year of data, **3** have ≥ 20% of days in a 0.1 m band that is nearly their shallowest level; Bachupally's type is rare.
- **Cause still unknown.** A sensor, installation or casing limit and a real overflow level both remain possible. Publisher questions: [DataPublisherQuestions](DataPublisherQuestions.md).

## D. Benchmarks and rainfall value

103 Monday cutoffs, 2023-01-02 to 2024-12-16; pooled training with targets ≤ the refit cutoff (every 4 weeks); one fixed setting per model, no tuning.

**Identical station-cutoffs for every method** (231 stations with ≥ 30). Ratio = MAE ÷ persistence MAE; below 1 is better.

| Method | Median station ratio | Stations ≤ 0.95 | Pooled ratio (90% interval) | June–Oct | Rest | Important declines |
| --- | --- | --- | --- | --- | --- | --- |
| Damped recent change | 1.095 | 1% | 1.089 (1.073–1.107) | 1.071 | 1.105 | 1.012 |
| Same period last year | 1.082 | 22% | 1.191 (1.068–1.341) | 1.333 | 1.058 | 0.793 |
| **Seasonal median of past years** | **0.889** | 66% | 0.900 (0.841–0.969) | 1.009 | 0.798 | **0.777** |
| Ridge, levels | 1.132 | 15% | 1.123 (1.054–1.212) | 1.163 | 1.085 | 0.925 |
| Ridge, + past rain | 1.133 | 18% | 1.126 (1.063–1.210) | 1.166 | 1.089 | 0.950 |
| XGBoost squared error, levels | 0.946 | 51% | 0.964 (0.892–1.053) | 1.082 | 0.853 | 0.854 |
| XGBoost squared error, + past rain | 0.944 | 52% | 0.965 (0.894–1.054) | 1.082 | 0.856 | 0.862 |
| XGBoost absolute error, levels | 0.900 | 65% | 0.899 (0.852–0.949) | 0.990 | 0.814 | 0.835 |
| **XGBoost absolute error, + past rain** | **0.893** | 70% | **0.891 (0.849–0.933)** | 0.972 | 0.814 | 0.845 |
| *Oracle* XGBoost absolute error | *0.765* | *87%* | *0.805 (0.778–0.834)* | *0.812* | *0.799* | *0.797* |

"Important declines": falls at or above the station's own earlier 90th percentile and at least 0.10 m.

**Rain increment** (all 24,149 scored station-cutoffs, 332 stations):

| Comparison | Pooled ratio (90% interval) | Stations improved |
| --- | --- | --- |
| XGBoost absolute: past rain vs levels | 0.993 (0.984–1.000) | 69% |
| XGBoost squared: past rain vs levels | 1.004 (0.997–1.011) | 55% |
| Ridge: past rain vs levels | 1.004 (0.985–1.023) | 48% |
| XGBoost absolute: oracle vs past rain | 0.914 (0.884–0.950) | 93% |

**Best model against the seasonal benchmark, like for like:** median station ratio 1.001; better at 49% of stations; pooled 0.990 (0.956–1.020). **A tie.**

**Stop rules**

| Rule (fixed before the run) | Mechanical result | Assessment |
| --- | --- | --- |
| Oracle median ratio ≤ 0.90 | **Met** (0.775) | Rain over the window carries information |
| Past-rain candidate ≤ 0.95 and better than the best benchmark | Met: 0.897 vs 0.899 | **I treat this as not met.** The code compared medians over different station sets (332 vs 233). On identical cutoffs it ties. This comparison was added after seeing results |

Other results: absolute-error training matters (0.900 vs 0.946), matching the MAE gate. Ridge is clearly worse. On identical cutoffs by year, the best model vs the seasonal median scores 0.925 vs 0.934 (2023) and 0.862 vs 0.818 (2024). In 13 pilot-district stations: past-rain model 0.871, levels 0.861, seasonal median 0.888; too few to conclude.

**Limits of D:** archive rainfall is final-quality data, not what was available at the time (a one-day lag was applied); stations are matched to cells with unverified coordinates; overlapping targets and shared weather make station results dependent; one fixed setting per model; no M1B-R result for Bachupally; 2025 and 2026 groundwater not used.

## E. Proposed multi-station training method

| Element | Proposal |
| --- | --- |
| Pool | Section B rule, applied from development data only |
| Target | 14-day change in daily median depth |
| Features | Level changes over 1, 3, 7, 14 days; day of year. **Drop past-rain features** unless a later test shows value |
| Objective | Absolute error |
| Training | All pool stations, rows with target ≤ cutoff, refit every 4 weeks |
| Test stations | Need not be in the pool |
| Weighting | Equal per row now; equal per station is an open choice to test in development |
| Release | Per station (§G) |

## F. Data splits and evaluation protocol (proposed)

| Split | Period | Use |
| --- | --- | --- |
| Development | Targets ≤ 2024-12-31 | All choices |
| Calibration | Cutoffs and targets in 2025 | Interval only |
| T1, locked retrospective | 2026 Mondays to 11-09, the 15 stations in §B | Once, one frozen method |
| T2, prospective | Cutoffs after a freeze date | Unpublished shadow forecasts, append-only |

Cutoffs are purged at period boundaries. Inputs must be available at the issue time.

**What has already been inspected**

| Stations | Period | What was seen |
| --- | --- | --- |
| Bachupally | All, to 2026-11-27 | Forecast errors (M1B), plateau, rain relation. **No longer an independent test** |
| Uppal Ghmc, Chengicherla | All | Levels and coverage discussed (M1A) |
| All stations | All | Read by M1A cleaning: flags, coverage, latest depths |
| All stations | ≤ 2025 | Descriptive screening; measured-rule episode counts for some pilot stations |
| All stations | ≤ 2024 | M1B-R forecast errors |
| 15 proposed test stations | 2025–2026 | Day counts only in this study; **no forecast error ever computed** |
| Rainfall | 2021–2026 | Quality profiling (inputs, not outcomes) |

**Limitation:** T1 is untouched only in the sense that no forecast was scored on it. The same 2026 monsoon was seen through Bachupally, and the values passed through earlier processing. Only T2 is fully untouched. **Do not open T1 now**: no candidate has earned it.

## G. Proposed release criteria (not approved; fix before any locked test)

**Group gate for a method** (≥ 10 pre-listed stations, errors resampled in 4-week blocks shared by all stations):

| ID | Criterion |
| --- | --- |
| G1 | Pooled ratio to persistence ≤ 0.95 and 90% interval upper bound < 1 |
| G2 | Pooled ratio to the best pre-specified benchmark ≤ 0.95 and upper bound < 1 |
| G3 | Median station ratio to persistence ≤ 0.95 |

**Station release** (all required, after the group gate):

| ID | Criterion |
| --- | --- |
| S1 | ≥ 15 non-overlapping windows (unchanged), ≥ 6 of them in June–October |
| S2 | Ratio to persistence ≤ 0.95 (unchanged) and 90% interval upper bound < 1 |
| S3 | Ratio to the seasonal benchmark ≤ 1.00 |
| S4 | June–October ratio to persistence ≤ 1.00 |
| S5 | Important-decline ratio to the benchmark ≤ 1.00 where ≥ 8 such cutoffs; otherwise stated as not assessable |
| S6 | A forecast available on ≥ 90% of scheduled Mondays |
| S7 | Interval only with ≥ 30 calibration errors and 70–90% coverage (unchanged) |

**Early-warning claim** (separate; no warning claim without it):

| ID | Criterion |
| --- | --- |
| E1 | ≥ 40 episodes pooled over ≥ 10 stations |
| E2 | Share warned ≥ 7 days before measured onset beats every benchmark by ≥ 10 points, 90% interval of the difference above 0, at no higher false-alert rate |
| E3 | ≤ 2 false alerts per station-year |

**Process:** one primary candidate per locked test; all stations reported; no rerun; the user releases each station.

### How the false-pass figures were estimated

1. **First estimate (M1B):** the bootstrap interval 0.812–1.207 gives a standard error of about 0.12, so a model with true ratio 1.00 falls at or below 0.95 with probability Φ(−0.42) ≈ **34%**.
2. **Resampling on development data:** each station's model errors are rescaled so its true ratio to a reference equals a chosen value; the paired errors are then resampled in 4-week blocks shared by all stations, 11 blocks (44 cutoffs) at a time, 1,000 times. Result for no skill against persistence: **34–35%** (block lengths of 2 and 8 gave 32% and 33%).

| True skill | Current rule | Proposed S2 + S3 | Group rule G2, 10 stations |
| --- | --- | --- | --- |
| Equal to persistence | 35% | 3.5% | — |
| Equal to the seasonal benchmark | **63%** | 20% | 6% |
| 5% better than the benchmark | 74% | 33% | 31% |
| 10% better | 83% | 48% | 70% |
| 15% better | 90% | 62% | not run |

- With hundreds of stations, at least one passes the current rule essentially always, even with no skill.
- **Trade-off:** the proposed rules cut false passes sharply and also miss many real but modest improvements.
- **Not simulated:** G1, G3, S1, S4–S6, E1–E3, and the joint group-plus-station rule. E-thresholds are untested proposals.
- Assumes future errors resemble 2023–2024 errors of one method; rescaling keeps their shape.

## H. Experimental model recommendations

| # | Recommendation |
| --- | --- |
| 1 | Release nothing. Keep "Outlook unavailable" |
| 2 | Don't open T1 |
| 3 | Adopt the seasonal median as the benchmark to beat |
| 4 | Stop adding past-rain features and don't add model families |
| 5 | **Next development test, one only:** XGBoost (absolute error) predicting the departure from the seasonal median, declared before running |
| 6 | **Then** test whether **archived rainfall forecasts** with their issue times keep part of the oracle gain. Needs a source and your authorization; none acquired |
| 7 | Start weekly snapshots now; they are the base for T2 |

Showing the seasonal median to users as "typical change at this time of year" would be a new product claim and a model decision. I haven't assumed it.

## I. Backend preparation

| Item | State |
| --- | --- |
| Shared data folder `D:\Projects\HydroPulse-Data` (`originals`, `rainfall`, `snapshots`, `evaluation`, `artifacts`, `manifests`, `processed`) | Created, outside both worktrees and any Git repository. `evaluation` is empty; pins are in `manifests\pins.json` |
| Originals | Referenced in `originals\manifest.json`; not moved or copied; raw paths unchanged |
| `backend/pipeline`: configuration, safe download (allow-listed HTTPS hosts, checked redirects, retry, resume, size and disk limits), immutable archive, provenance, manual import, verification | Implemented; **34 tests pass** |
| Weekly collection | `collect weekly`, run once successfully; **not scheduled**. Run it each week from the Claude worktree |
| Retention | Report only; nothing can delete a snapshot |
| Groundwater source | Published checksums equal the originals, so no copy was downloaded |
| Coordinate research | Publisher contact verified from portal metadata. A portal search showed no station-list dataset. It did list other Telangana groundwater series (manual monthly and quarterly, hourly telemetry), not acquired |
| Not done | Processing fingerprint, database lock, quality gates, publication, measured-only producer (waits for CT-03 agreement and CT-01), scheduler, runbook |

Weekly collection needs about 0.1 GB when the current-year groundwater file changes. About 26 GB was free on D: before these downloads.

## J. Shared interface contracts

| Contract | Status |
| --- | --- |
| CT-03 status and evidence | **User-approved**; awaiting Codex consumer agreement ([TRD §15.1](TRD.md)) |
| CT-05 model fields | **Partial**: six items approved; §15.2 proposed (error quantiles, visibility, nullability, consumer rules). Open: O1 minimum count for quantiles; O2 exceedance reliability, deliberately undefined |
| Others | Draft, unchanged |

## K. Integrity and reproducibility

| Check | Result |
| --- | --- |
| M1B artifacts | 12 files match their SHA-256 list; backup in `HydroPulse-Data\artifacts\m1b-backup-20261129\` verified |
| Original CSVs | MD5 `ca275a72…` and `6e2e70cf…` unchanged |
| Archived snapshots | 11 of 11 verify |
| M1B and M1A code | No tracked file changed; research code is new, in `ml/research/` |
| ML tests | **253 passed, 1 deselected**: the M1B real-data rerun, because it appends to the preserved evaluation log |
| Backend tests | 34 passed |
| Protocol | `ml/research/protocol.json` and code hashed before the first run |
| Change during the study | After seeing the first summary, one slow calculation in the gate simulation was vectorised (a station missing from a resample now counts as not passing). The run was repeated into a new folder; predictions, summary and eligibility are byte-identical |
| Analyses added after results | Like-for-like comparisons, release-rule simulations, relaxed target rule, plateau diagnostic. Scripts saved with the outputs |
| Saved outputs | `HydroPulse-Data\processed\m1br-dev-1\` with SHA-256 list, including the daily series used |
| Dependencies | None added |

## L. Blockers and decisions

| ID | Decision or blocker | Recommendation |
| --- | --- | --- |
| R-1 | Treat the past-rain candidate as not qualified; don't open T1 | Agree |
| R-2 | Run the one next development test (H5) | Approve |
| R-3 | Look for and download archived rainfall forecasts (non-Indian sources may be needed) | Approve the search only |
| R-4 | Release criteria G, S, E | Approve G and S for development reporting; revisit before any locked test |
| R-5 | Drop pool membership from the test-station rule; accept the 15-station list | Approve provisionally |
| R-6 | CT-05 §15.2 and O1 | Approve; require ≥ 30 for quantiles |
| R-7 | Commit this work (backend, research code and documents) | Approve commits; **no merge yet** |
| R-8 | Run `collect weekly` each week (manual, or authorize scheduling) | Manual for now |
| R-9 | Send the publisher questions | Please send |
| Blockers | CT-03 agreement (Codex); credential rotation before any database access; coordinate evidence before mapping; no usable station-level rainfall for Hyderabad | — |

## M. Codex handoff

Written to `.ai-context/HANDOFF.md`: approved CT-03, the CT-05 state, current forecast availability, data sources with units, dates and resolution limits, and blockers. No review request and no ML detail.
