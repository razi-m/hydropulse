"""T-ML: Watch rule, decision table, evidence quality, warning evaluation."""

import numpy as np
import pandas as pd
import pytest

import ml_synthetic as s
from hydropulse_ml import evidence as e, warnings_eval as w, watch


def daily(start, end, function):
    index = pd.date_range(start, end, freq="D")
    return pd.Series([float(function(d)) for d in index], index=index)


FLAT = daily("2023-01-01", "2026-12-31", lambda d: 10.0)


# ---------------------------------------------------------------- observed window
def test_baseline_prefers_day_14_then_earlier_on_ties():
    values = daily("2023-01-01", "2026-03-31", lambda d: d.toordinal() % 1000)
    t0 = pd.Timestamp("2026-03-31")
    for removed, expected in [([], 14), ([14], 15), ([14, 15], 13), ([14, 15, 13], 16),
                              ([14, 15, 13, 16], 12)]:
        changed = values.copy()
        for back in removed:
            changed[t0 - pd.Timedelta(days=back)] = np.nan
        result = watch.observed_trigger(changed, t0)
        assert result.duration_days == expected
        assert result.trigger.change_m == pytest.approx(
            changed[t0] - changed[t0 - pd.Timedelta(days=expected)])
    changed = values.copy()
    for back in (12, 13, 14, 15, 16):
        changed[t0 - pd.Timedelta(days=back)] = np.nan
    assert watch.observed_trigger(changed, t0).trigger.reason == "no reading about 14 days earlier"


def test_observed_needs_ten_of_fifteen_days():
    t0 = pd.Timestamp("2026-03-31")
    values = FLAT.copy()
    for back in range(1, 6):
        values[t0 - pd.Timedelta(days=back)] = np.nan
    ten = watch.observed_trigger(values, t0)
    assert ten.window_valid_days == 10 and ten.trigger.state != watch.UNAVAILABLE
    values[t0 - pd.Timedelta(days=6)] = np.nan
    nine = watch.observed_trigger(values, t0)
    assert nine.trigger.state == watch.UNAVAILABLE and "gaps" in nine.trigger.reason


def test_reference_uses_same_duration():
    values = daily("2023-01-01", "2026-06-30", lambda d: d.toordinal() * 0.5)
    for duration in (12, 14, 16):
        refs, _ = watch.reference_changes(values, "2026-06-30", "2026-06-30", duration)
        assert refs and all(r == pytest.approx(duration * 0.5) for r in refs)


# ---------------------------------------------------------------- seasonal reference
def test_reference_uses_only_prior_years_within_fifteen_days():
    values = daily("2023-01-01", "2026-12-31", lambda d: d.year * 1000 + d.day_of_year)
    refs, years = watch.reference_changes(values, "2026-06-30", "2026-06-30", 14)
    assert years == 3 and len(refs) == 3 * 31
    later = values.copy()
    later["2026-01-01":] = 0.0
    assert watch.reference_changes(later, "2026-06-30", "2026-06-30", 14) == (refs, years)


def test_reference_wraps_the_year_end_without_adding_a_year():
    values = daily("2023-01-01", "2026-01-05", lambda d: 1.0)
    refs, years = watch.reference_changes(values, "2026-01-05", "2026-01-05", 14)
    # anchors 5 Jan 2024 and 2025 give 31 days each; 2023 starts too late for most;
    # the 2026 instance contributes 21-31 Dec 2025.
    assert years == 3
    ends_2025_december = 11
    assert len(refs) >= 2 * 31 + ends_2025_december
    only_one = daily("2024-12-01", "2026-01-05", lambda d: 1.0)
    assert watch.reference_changes(only_one, "2026-01-05", "2026-01-05", 14)[1] == 1


def test_forecast_reference_is_centred_on_the_target_day():
    values = daily("2023-01-01", "2026-12-31",
                   lambda d: 0.0 if d.month != 7 else d.day * 1.0)
    refs, _ = watch.reference_changes(values, "2026-07-01", "2026-07-15", 14)
    july, _ = watch.reference_changes(values, "2026-07-01", "2026-03-15", 14)
    assert max(refs) > 0 and all(r == 0 for r in july)


def test_late_december_window_reaches_into_the_first_year_of_data():
    values = daily("2025-01-01", "2026-12-28", lambda d: 1.0)
    refs, years = watch.reference_changes(values, "2026-12-28", "2026-12-28", 3)
    # 4-12 Jan 2025 belong to the 28 Dec 2024 instance; 13-31 Dec 2025 to the 2025 one.
    assert years == 2 and len(refs) == 9 + 19


def test_leap_day_anchor():
    values = daily("2024-01-01", "2028-03-31", lambda d: 1.0)
    refs, years = watch.reference_changes(values, "2028-02-29", "2028-02-29", 14)
    assert years >= 3 and len(refs) > 90


def test_eligibility_needs_two_years_and_ten_values():
    assert watch.classify(1.0, [0.0] * 20, 1).state == watch.UNAVAILABLE
    assert watch.classify(1.0, [0.0] * 9, 3).state == watch.UNAVAILABLE
    assert watch.classify(1.0, [0.0] * 10, 2).state == watch.UNUSUAL
    assert watch.classify(1.0, [], 0).reason == "not enough past years"


# ---------------------------------------------------------------- percentile and severity
def test_midrank_percentile_with_ties():
    assert watch.midrank_percentile(2.0, [1, 2, 2, 3]) == 50.0
    assert watch.midrank_percentile(0.0, [0, 0, 0, 0]) == 50.0
    assert watch.midrank_percentile(5.0, [1, 2, 3, 4]) == 100.0
    assert watch.midrank_percentile(0.1 + 0.2, [0.3, 0.3]) == 50.0


def test_unusual_needs_percentile_90_and_minimum_decline():
    reference = [0.0] * 100
    assert watch.classify(0.10, reference, 3).state == watch.UNUSUAL
    assert watch.classify(0.0999, reference, 3).state == watch.NORMAL
    assert watch.classify(-5.0, [-10.0] * 100, 3).state == watch.NORMAL  # recovering
    ninety = [0.0] * 90 + [9.0] * 10
    assert watch.classify(1.0, ninety, 3).percentile == 90.0
    assert watch.classify(1.0, ninety, 3).state == watch.UNUSUAL
    assert watch.classify(1.0, [0.0] * 89 + [9.0] * 11, 3).state == watch.NORMAL


@pytest.mark.parametrize("percentile,n,band,capped", [
    (90, 10, 1, False), (94.9, 100, 1, False), (95, 100, 2, False), (98.9, 100, 2, False),
    (99, 100, 3, False), (99, 50, 3, False), (99, 49, 2, True), (99, 20, 2, True),
    (99, 19, 1, True), (96, 19, 1, True), (96, 20, 2, False)])
def test_severity_bands_and_small_sample_cap(percentile, n, band, capped):
    assert watch.severity(percentile, n) == (band, capped)


def test_capped_trigger_says_so():
    trigger = watch.classify(1.0, [0.0] * 12, 3)
    assert (trigger.severity_band, trigger.severity_capped) == (1, True)
    assert "severity capped" in trigger.reason


# ---------------------------------------------------------------- decision table
U, N, X = watch.UNUSUAL, watch.NORMAL, watch.UNAVAILABLE


@pytest.mark.parametrize("observed,forecast,status,trigger,label", [
    (U, U, "watch", "both", "Watch: observed and forecast decline"),
    (U, N, "watch", "observed", "Watch: observed decline"),
    (U, X, "watch", "observed", "Watch: observed decline"),
    (N, U, "watch", "forecast", "Watch: forecast decline"),
    (X, U, "watch", "forecast", "Watch: forecast decline"),
    (N, N, "no_unusual_decline", None, "No unusual decline detected (measured or forecast)"),
    (N, X, "no_unusual_decline", None, "No unusual measured decline · Outlook unavailable"),
    (X, N, "no_unusual_decline", None,
     "No unusual decline in the forecast · Measured evidence unavailable"),
    (X, X, "insufficient_data", None, "Insufficient data")])
def test_decision_table(observed, forecast, status, trigger, label):
    assert watch.decide(observed, forecast) == {"status": status, "trigger": trigger,
                                                "label": label}
    stale = watch.decide(observed, forecast, stale=True, t0="2026-01-01")
    assert stale["status"] == "insufficient_data" and "2026-01-01" in stale["label"]


def test_decision_rejects_unknown_state():
    with pytest.raises(ValueError):
        watch.decide("high", N)


@pytest.mark.parametrize("age,stale", [(7, False), (8, True)])
def test_stale_after_seven_days(age, stale):
    assert watch.is_stale("2026-01-01", pd.Timestamp("2026-01-01")
                          + pd.Timedelta(days=age)) is stale


def test_overall_severity_takes_the_highest_unusual_band():
    one = watch.Trigger(U, severity_band=1, severity_capped=True)
    three = watch.Trigger(U, severity_band=3)
    assert watch.overall_severity(one, three) == (3, False)
    assert watch.overall_severity(one, watch.Trigger(N)) == (1, True)
    assert watch.overall_severity(watch.Trigger(N), watch.Trigger(X)) == (None, False)


# ---------------------------------------------------------------- evidence (R02)
@pytest.mark.parametrize("age,expected", [(0, 1.0), (2, 1.0), (4.5, 0.5), (7, 0.0), (30, 0.0)])
def test_freshness(age, expected):
    assert e.freshness(age) == pytest.approx(expected)


def test_completeness_counts_the_28_days_to_t0():
    values = FLAT.copy()
    values["2026-03-01":"2026-03-06"] = np.nan
    share, missing = e.completeness(values, "2026-03-28")
    assert (share, missing) == (22 / 28, 6)
    assert e.completeness(values, "2026-04-28") == (1.0, 0)


def test_formulas():
    assert e.observed_evidence(1.0, 0.5) == 75
    assert e.forecast_evidence(1.0, 1.0, 0.15) == 85
    assert e.forecast_evidence(0.0, 0.0, 9.0) == 30
    assert e.forecast_evidence(1.0, 1.0, -1.0) == 70
    assert e.skill_component(0.3) == 1.0


@pytest.mark.parametrize("raw,rounded,band", [
    (49.4, 49, "low"), (49.5, 50, "medium"), (74.4, 74, "medium"), (74.5, 75, "high"),
    (100.0, 100, "high"), (0.0, 0, "low")])
def test_rounding_half_up_and_band_edges(raw, rounded, band):
    assert e.round_half_up(raw) == rounded and e.band(rounded) == band
    assert e.observed_evidence(raw / 100, raw / 100) == rounded


def test_headline_follows_the_severity_setting_trigger():
    assert e.headline(3, 40, 1, 90) == 40
    assert e.headline(2, 40, 2, 90) == 90
    assert e.headline(None, 60, 1, 55) == 55
    assert e.headline(None, 60, None, 90) == 60
    assert e.headline(None, None, None, 90) == 90
    assert e.headline(None, None, None, None) is None


def test_ranking_is_deterministic():
    def item(name, status, band=None, head=None, other=None, station="st"):
        return {"display_name": name, "status": status, "severity_band": band,
                "headline_evidence": head, "other_evidence": other, "station_id": station}

    ordered = [
        item("z", "watch", 3, 10), item("y", "watch", 2, 90), item("x", "watch", 2, 80, 50),
        item("w", "watch", 2, 80, None), item("a", "watch", 1, 99),
        item("a", "insufficient_data"), item("a", "no_unusual_decline", head=99),
        item("b", "no_unusual_decline", head=50, station="st_1"),
        item("b", "no_unusual_decline", head=50, station="st_2")]
    shuffled = [ordered[i] for i in (4, 8, 0, 6, 2, 7, 1, 5, 3)]
    assert sorted(shuffled, key=e.ranking_key) == ordered


def test_fallback_actions():
    assert "verification" in e.action_text("watch", "low")
    assert "backup supply" in e.action_text("watch", "high")
    assert "No action" in e.action_text("no_unusual_decline", "high")
    assert "unknown" in e.action_text("insufficient_data", None)


# ---------------------------------------------------------------- historical warnings
@pytest.mark.parametrize("state,event,expected", [
    (U, True, w.HIT), (U, False, w.FALSE_ALARM), (N, True, w.MISS), (N, False, w.QUIET),
    (X, True, w.NO_FORECAST), (X, False, w.NO_FORECAST)])
def test_outcome_classification(state, event, expected):
    assert w.outcome(state, event) == expected


SERIES = s.series("2023-01-01", "2026-11-27", seed=4, noise=0.15)


def evaluation_table(predicted):
    cutoffs = pd.date_range("2026-01-05", "2026-11-09", freq="W-MON")
    table = s.results("evaluation", cutoffs, 0.0, predicted)
    return table


def test_failed_gate_never_counts_hits_or_misses():
    rows, _ = w.evaluate(SERIES, evaluation_table(5.0), False, s.config())
    summary = w.summarise(SERIES, rows, 0)
    outcomes = summary["outcomes"]
    assert outcomes["forecast_unavailable"] == len(rows) > 0
    assert sum(outcomes[k] for k in ("hit", "false_alarm", "miss", "correct_quiet")) == 0
    assert summary["precision"] is None and summary["recall"] is None
    assert summary["events_without_forecast"] == summary["realised_unusual_cutoffs"]


def test_passed_gate_classifies_forecasts():
    rows, _ = w.evaluate(SERIES, evaluation_table(50.0), True, s.config())
    summary = w.summarise(SERIES, rows, 0)
    assert summary["outcomes"]["hit"] == summary["realised_unusual_cutoffs"]
    assert summary["outcomes"]["miss"] == 0
    assert summary["outcomes"]["hit"] + summary["outcomes"]["false_alarm"] == len(rows)


def test_missing_and_implausible_predictions_are_unavailable():
    table = evaluation_table(0.0)
    table.loc[0, "status"] = "missing_lags"
    table.loc[1, "implausible"] = True
    rows, _ = w.evaluate(SERIES, table, True, s.config())
    reasons = rows.set_index("cutoff")["forecast_unavailable_reason"]
    assert reasons[table.loc[0, "cutoff"]] == "no model prediction"
    assert reasons[table.loc[1, "cutoff"]] == "implausible forecast"


def test_events_are_runs_of_consecutive_weeks_and_lead_time_sign():
    cutoffs = pd.to_datetime(["2026-03-02", "2026-03-09", "2026-03-23", "2026-03-30"])
    rows = pd.DataFrame({"cutoff": cutoffs, "event": [True, True, True, False],
                         "forecast_state": [U, N, N, N]})
    assert [len(g) for g in w.events(rows)] == [2, 1]
    rising = daily("2023-01-01", "2026-06-30",
                   lambda d: 10 + max(0, (d - pd.Timestamp("2026-03-03")).days) * 0.3)
    leads = w.lead_times(rising, rows)
    assert leads[0]["first_forecast_unusual"] == "2026-03-02"
    assert leads[0]["first_observed_unusual"] > "2026-03-02" and leads[0]["lead_days"] > 0
    assert leads[1]["first_forecast_unusual"] is None and leads[1]["lead_days"] is None


def test_evaluation_rows_ignore_data_after_each_target():
    rows, _ = w.evaluate(SERIES, evaluation_table(0.2), True, s.config())
    cut = rows["cutoff"].iloc[len(rows) // 2]
    changed = SERIES.copy()
    changed[changed.index > cut + pd.Timedelta(days=14)] = 999.0
    other, _ = w.evaluate(changed, evaluation_table(0.2), True, s.config())
    keep = rows["cutoff"] <= cut
    pd.testing.assert_frame_equal(rows[keep].reset_index(drop=True),
                                  other[other["cutoff"] <= cut].reset_index(drop=True))
