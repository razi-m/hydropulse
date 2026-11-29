# HydroPulse: L0 borewell stress and Watch verification review

| | |
| --- | --- |
| **Status** | Preparation and diagnostics, 2026-11-29 (Claude, subagent B2). **Nothing is approved or published.** `l0_stress` stays null. All ten Watches stay `needs_verification` (D-09) |
| **Code** | Claude worktree (`D:\Projects\HydroPulse-Claude`), uncommitted: `ml/hydropulse_ml/l0_assessment.py`, `watch_review.py`, `ml/tests/test_watch_review.py`, `test_l0.py`; `l0.py` and `backend/config/l0_vectors.proposal-1.json` unchanged |
| **Data** | Local publication `000003_run10` (checksums verified, unchanged), data to 2026-11-27 |
| **Outputs** | `ml/artifacts/watch_review/` (Git-ignored): `l0_snapshot_diagnostic.json`, `watch_diagnostics.json`, `verification_status.json` |
| **Run** | From `ml\`: `python -m hydropulse_ml.l0_assessment` and `python -m hydropulse_ml.watch_review`. Repeated runs gave byte-identical files |
| **Tests** | 88 passed (`test_l0.py` 72, `test_watch_review.py` 16). No other tests were run |
| **Not done** | No forecast or model error, database, network, publication change or rule change |

## 1. L0: area borewell stress

### 1.1 What is settled and implemented

`l0_assessment.assess` returns facts, availability and limitations. It **never returns a level**. A station is either `not_assessable` or `level_rules_not_approved`.

| Behaviour | Basis |
| --- | --- |
| Label "Borewell stress near this station", never "your borewell" | FR20 |
| Issued `insufficient_data`, a station with no newer reading for more than 7 days, or an issued input older than 7 days: not assessable. The issued record is unchanged | FR8, TRD §5.3.5 |
| No exploitation category, assessment year or unit: category explicitly `unavailable` with the reason. It never blocks the other facts | FR18; confirmed decision to show unavailable and always show the year (the unit requirement follows "finest verified unit") |
| A Watch carries `needs_verification`. Applied to any Watch passed in without a state (fail-closed; D-09 names the current ten) | D-09 |
| Coordinates other than `confirmed` are listed as a limitation | D-08 |
| No seasonal percentile (fewer than 2 prior years): not assessable | **Conservative choice.** The two-prior-year rule is confirmed for Watches; for L0 it sits in the proposed table (L0-4) |

`l0.area_stress` (the TRD table) is applied only through `proposed_level`, marked `approved: false`. A test checks that backend code imports no `l0*` module.

### 1.2 Required inputs and missing-input behaviour

| Input | Needed | If missing |
| --- | --- | --- |
| Issued warning: status, measurement day | yes | Not assessable (`no_issued_warning`, `no_valid_reading`) |
| Read day and the station's newest valid day | yes (newest defaults to the issued day) | Stale inputs give `station_stale` or `issued_input_stale` |
| Seasonal depth percentile | yes | `seasonal_history_insufficient` |
| Severity band (capped) | for a Watch | Required by the proposed table; an error there |
| Evidence band | shown | Shown as null; the proposed table ignores it |
| Exploitation category, assessment year, unit | optional | `unavailable`; limitation "not evaluated; does not mean safe" |
| Verification state | for a Watch | `needs_verification` |
| Coordinate status | shown | Limitation |

An unknown status or category label, or a measurement day after the read day, is rejected.

**Relationship with the observed Watch.** L0 reads the issued status and severity and never changes them. A stale Watch stays a Watch in History while L0 is not assessable.

### 1.3 Seasonal depth percentile: meaning and limits

- It is the mid-rank of D(t0) among prior-year daily medians within ±15 days of t0's day of year. Higher means deeper than more of them.
- It isn't a probability and has no size: 100 can mean 1 mm deeper than every prior value. `season_depth` therefore also returns the sample size, years, deepest prior value and the excess over it.
- Daily values are autocorrelated; two years is very little history.
- The stored value uses unrounded medians. Recomputing from the 3-decimal daily table changed one station of 146 (`st_7e44db5fe94b`, 71.7 stored, 72.3 recomputed; a tie created by rounding).

General limits: a station describes the resting level near itself; in hard rock a borewell can weaken much earlier; drawdown and mechanical faults aren't covered; latest-revision data; IST assumed.

### 1.4 One-snapshot diagnostic (issue day 2026-11-29)

| Measure | Result |
| --- | --- |
| Stations | 146: 71 with inputs for a level, 75 not assessable |
| Reasons (overlap) | issued insufficient 75; station and input stale 39; seasonal history short 34 |
| Prior years among the 71 | 2 years: 50; 3: 10; 4: 11. Smallest sample 24 values |
| Percentile among the 71 | at 100: **58**; at 90 or more: 61 |
| **Unapproved table** | High 10 (exactly the ten Watches), Elevated **51** (72% of the 71, none with a Watch), Normal 10 |

The proposed thresholds look close to degenerate on this snapshot. This is **not** the planned check (no level above 70% of station-weeks in the evaluation period, ImplementationPlan §5b), which has not been run. No category was supplied.

## 2. Open decisions (one table)

| ID | Question | Options | Recommendation | Consequence |
| --- | --- | --- | --- | --- |
| L0-1 | Approve the level table (severity ≥ 2, P90, P75)? | approve; change; defer | Defer; run the §5b check first | L0 stays facts only. Approving now gives 72% Elevated on this snapshot. M2 requires L0 for every published station |
| L0-2 | Minimum history for the percentile | 2 years; add ≥ 10 values; require 3 years; add a depth margin | Require ≥ 10 values and show years and excess; study 3 years and a margin before choosing | ≥ 10 removes none of the 71; 3 years would remove 50; a margin has no evidence yet |
| L0-3 | A `needs_verification` Watch in L0 | count and flag; ignore until verified; not assessable | Count and flag; don't let it trigger supply or tanker actions (A04, B02) until verified | Today all ten would be High. Ignoring it hides an issued signal |
| L0-4 | Watch without a percentile | not assessable; Elevated or High from the Watch | Not assessable; Watch stays visible | TRD rows "Any Watch" and "fewer than 2 prior years" overlap and need this order |
| L0-5 | Severity used for High | capped; raw | Capped | A small sample can't become High through severity |
| L0-6 | Value compared with thresholds | stored 1-decimal; recomputed | Stored; consumers never recompute | Avoids rounding differences (§1.3) |
| L0-7 | Missing, saline or old category | ignore; raise; block | Never raises or lowers; latest published edition only; none until unit assignment is verified | The P75 row stays unused for now |
| L0-8 | "Normal" without a category | plain; qualified | "Normal; extraction category not evaluated" | No blanket reassurance |
| L0-9 | Low evidence band | affects level; displayed only | Displayed only | Action proportionality handles it |
| WV-1 | Adopt the verification checklist (§4)? | adopt; adopt dimensions only; defer | Adopt dimensions and human sign-off; keep numbers as proposals | Without approval nothing can become verified |
| WV-2 | Latest day with one reading | verification criterion; rule change; ignore | Criterion now, re-check at the next refresh; test any rule change on development data | At ≥ 2 readings, none of the ten passes today |
| WV-3 | Coordinates needed for a notification | `confirmed` only; `plausible` plus an on-site observation of the station; any | `confirmed`, where an on-site identification with a citation may supply it; never `conflict` or `unverified` unresolved | No station is confirmed today, so no notification is possible |
| WV-4 | Carry verification in a contract (§5)? | new append-only record; flag on the warning; none | New record, through the change procedure with Codex | Issued records stay immutable |

## 3. The ten Watches

All reproduce from reading-level data, and daily levels match the publication. **Alternatives are diagnostics only.** "≥2" applies a minimum of 2 ok readings per day to the window and reference (≥3 gave the same result except at Pirjadiguda). "−1 day" ends the window one day earlier. Change in metres, deeper water.

| Area (station) | Issued: change, band, t0 | ≥2 / −1 day | Reading-level findings | Reference; coordinates |
| --- | --- | --- | --- | --- |
| Nadivanaparthy (`st_0f981712830a`) | 0.39, 2 capped, 11-26 | 0.40 / 0.40, unusual | 1 reading on t0 and on 11-21. No missing or flagged values in window; 18% of all history flagged (at or above ground). No data for 11-27 | 36 values, 3 years, holds leaving any year out; plausible |
| Nanakramguda_1 (`st_16660a71b89d`) | 1.19, 3, 11-27 | 1.34 / 1.34, unusual (≥2 gives band 2) | 1 reading on t0. Large reading-to-reading moves are normal here (90-day P99 0.58 m) | 59, **2 years**; plausible |
| Ippalapalle (`st_37d256ada17d`) | 0.34, 3, 11-27 | 0.40 / 0.40, unusual | 1 reading on t0. Smooth; 0.075 m above the largest prior change | 95, 4 years, holds leaving any year out; plausible |
| Pirjadiguda (`st_5a4f33da4cfc`) | 3.32, 3, 11-23 | ≥2: ends 11-21, 2.21 unusual; **≥3: ends 10-29, −0.11 normal** / 11-22: 2.20 unusual, band 2 | **32 of 60 window readings flagged** (source +1.0); every day rests on 1 or 2 readings; t0 on 1. Last step +1.49 m. **All 13 readings after t0 are flagged**. Very noisy (90-day P99 reading step 5.6 m) | 87, 3 years, holds; plausible |
| Pedda Shapoor (`st_67dd549de04f`) | 1.92, 3, 11-27 | 1.81 / 1.81, unusual | 1 reading on t0. Gradual; 1.09 m above prior maximum; 34-day gap in June–July | 88, 3 years, holds; plausible |
| Masab Tank Polytechnic (`st_72e755954149`) | 1.13, 2 capped, 11-27 | 1.14 / 1.14, unusual | 1 reading on t0. Gradual; no flags in any period | 34, **2 years**; plausible |
| Kothapet_2 (`st_7d4a77b1af73`) | 0.63, 3, 11-24 | 0.79 / 0.79, unusual | 1 reading on t0; no later data. A 0.28 m reading step on 11-23, 0.16 m left by day end. Only 0.045 m above prior maximum | 60, **2 years**; **unverified** |
| Kapra_1 (`st_7fc212aed36c`) | 0.49, 2 capped, 11-27 | **0.16 / 0.16, normal** (P2.9, P2.2) | **Rests on one 00:00 reading, +0.33 m in 6 h.** Similar 00:00 rises on 11-14 and 11-20 (0.24 m each) had only about 0.06 m left by that day's last reading; 11-24 shows the same shape. Comparing 00:00 with 00:00 on the baseline day still gives 0.49 m | 45, **2 years**; plausible |
| Ameerpet_1 (`st_f20fc16554a5`) | 0.66, 3, 11-27 | 0.72 / 0.72, unusual (≥2 gives band 2) | 1 reading on t0. Gradual; clean window | 56, **2 years**; **conflict** (shares coordinates with Gaganpahad) |
| China Kandiguda (`st_f2e131e04e41`) | 0.95, 2 capped, 11-27 | 0.89 / 0.89, unusual | 1 reading on t0. Gradual; clean; 0.072 m above prior maximum | 43, **2 years**; plausible |

Across the ten: no window has a missing day; no identical-value run reaches 7 days in the last 90 (longest 0.5 day); no latest depth sits in the station's densest depth band; none has a later complete day. Only Pirjadiguda has flagged readings in its window. With 2 years, leaving one out makes the reference ineligible, so robustness cannot be tested.

Surviving the alternatives shows only that a result doesn't hinge on the endpoint. It doesn't show that the sensor is right or that nearby wells are affected. Kapra_1's earlier rises fell back; whether the latest one did isn't in the data.

## 4. Evidence before a Watch could support a notification

Four different statements, never merged:

| Statement | Meaning | Today |
| --- | --- | --- |
| Rule-based observed Watch | The unchanged rule fired on the published data | Issued, ten |
| Station-quality verification | The readings behind it are adequate | None |
| Coordinate verification | The station is where it is shown (`confirmed`) | None |
| Confirmed local conditions | Independent evidence of a decline nearby | None |

Proposed checklist (`watch-verification-proposal-1`). **Every criterion and number is a proposal.** Meeting all machine checks does not verify a Watch.

| ID | Criterion | Not met / not available today |
| --- | --- | --- |
| DQ1 | Trigger reproduces from checksummed readings | 0 / 0 |
| DQ2, DQ3 | At least 2 ok readings on the latest and baseline days | 10 / 0; 0 / 0 |
| DQ4 | Still unusual using only days with ≥ 2 readings | 1 / 0 |
| DQ5 | Still unusual ending 1 day earlier | 1 / 0 |
| DQ6 | Still unusual on ≥ 1 later day with 4 readings | 0 / 10 |
| DQ7 | No missing day in the window | 0 / 0 |
| DQ8 | ≤ 5% of window readings flagged | 1 / 0 |
| DQ9 | No single daily step ≥ 70% of the change | 0 / 0 (Kapra_1 is 69.1%) |
| DQ10 | No identical run ≥ 7 days in 90 days | 0 / 0 |
| DQ11 | ≥ 3 prior years and ≥ 20 reference values | 6 / 0 |
| DQ12 | Every prior year can be left out and it stays unusual | 0 / 6 |
| CO1 | Coordinates `confirmed` with a cited independent source | 10 / 0 |
| LE1 | Independent local water-level observation within ±7 days supports a decline | 0 / 10 |
| LE2 | Data owner or field check finds no sensor, maintenance or processing cause | 0 / 10 |
| HS1 | Named person records outcome, date, evidence and fingerprint | all pending |

DQ4 passes at Pirjadiguda although the end day moves back two days; a reviewer must read the end day too. DQ9 just misses Kapra_1, which shows why one threshold can't stand alone.

Not accepted as local evidence (proposal): neighbouring stations, agreement between the same publisher's services, news reports without a dated measurement, or the absence of complaints. A society's borewell observation could count only with consent, a date and a stated method; it describes that borewell.

### Status file

`verification_status.json` is keyed `station_id|measurement_day`. Each entry holds `verification_state` (always `needs_verification`; no code path sets another), `notification_eligible: false`, the separate dimensions, criterion results, `signoff: null`, `issued_record_sha256` and `evidence_fingerprint` (baseline, latest value, reference sample and window readings). Revised data change the fingerprint. The record hash differs between re-publications because it includes the issue time. File-level fields record the criteria version, proposed values and input checksums.

## 5. Contract proposal (not implemented)

To be raised through AgentRules §6.4; database work is Codex's and any live migration needs the user (D-06).

- **Append-only `watch_verification_events`:** `station_id`, `measurement_day`, `evidence_fingerprint`, `criteria_version`, `state` (`needs_verification`, `verified`, `rejected`, `withdrawn`), per-dimension states, `decided_at`, reviewer and evidence references (private), optional public note.
- **Producer:** each issued Watch carries its `evidence_fingerprint`. Issued warnings are never updated.
- **Read model:** `watch_verification_state` is the latest event matching station, day **and** fingerprint; otherwise `needs_verification`. Non-Watches have null.
- **Writer:** only an authorized human review path may write `verified`; the routine publisher may not.
- **Notifications (M3):** require `verified`, current inputs (TRD §5.3.5), resolved coordinates (WV-3) and consent. This adds to TRD §5.6 and changes its candidate rule.
- **Visibility:** public clients get the state and public note only (D-03).
- **Open:** expiry of a verification, whether a later measurement day inherits it (proposal: no), and binding to the rule version.

## 6. Limitations and follow-ups

- One source, latest revision, no independent measurement. Nothing here confirms or refutes a Watch.
- Leave-one-year-out, filtered-day and same-clock results are descriptive and were chosen after the earlier screening had been seen. 2026 levels were inspected; no forecast or model error was computed.
- [StationQualityReport](StationQualityReport.md) used publication `000001`; readings and daily levels are identical in `000003`.
- [M2-Preparation](M2-Preparation.md) §2 still describes the early-January percentile divergence; `payload.py` and the vectors now agree (its maintainer should update the note).
- For the publisher: the meaning of +1.0 values (Pirjadiguda) and the recurring 00:00 rises (Kapra_1).
