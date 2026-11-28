"""T-ML: features, leakage, boundaries, selection, gate, intervals, model identity."""

import numpy as np
import pandas as pd
import pytest

import ml_synthetic as s
from hydropulse_ml import backtest as bt, benchmarks, evaluation, features, intervals, model, watch
from hydropulse_ml.daily import daily_levels
from hydropulse_ml.validation import flag_readings

SERIES = s.series(gaps=[("2022-11-10", "2023-05-31"), ("2024-06-05", "2024-06-25")])


def scramble_after(values: pd.Series, cutoff) -> pd.Series:
    """Replace everything after the cutoff with unrelated numbers."""
    changed = values.copy()
    later = changed.index > pd.Timestamp(cutoff)
    changed[later] = np.random.default_rng(9).uniform(1, 90, later.sum())
    return changed


# ---------------------------------------------------------------- features
def test_feature_values():
    values = pd.Series(np.arange(40, dtype=float), index=pd.date_range("2026-01-01", periods=40))
    row = features.cutoff_row(values, "long", "2026-02-05").iloc[0]
    assert [row[f"lag_{k}"] for k in (0, 1, 2, 3, 7, 14, 21, 28)] == [35, 34, 33, 32, 28, 21, 14, 7]
    assert (row["change_7d"], row["change_14d"], row["days_since_previous"]) == (7, 14, 1)
    assert row["doy_sin"] ** 2 + row["doy_cos"] ** 2 == pytest.approx(1)
    assert list(features.cutoff_row(values, "core", "2026-02-05").columns) == (
        features.feature_names("core"))


def test_days_since_previous_valid_day():
    values = pd.Series(np.arange(40, dtype=float), index=pd.date_range("2026-01-01", periods=40))
    values.iloc[20:23] = np.nan
    frame = features.feature_frame(values, "core", values.index.max())
    # Core lag 1 is required, so every usable row follows a valid day.
    assert len(frame) and (frame["days_since_previous"] == 1).all()


def test_missing_lag_drops_the_row_and_is_never_filled():
    values = pd.Series(np.arange(60, dtype=float), index=pd.date_range("2026-01-01", periods=60))
    values.iloc[30] = np.nan
    for feature_set, lags in features.FEATURE_SETS.items():
        frame = features.feature_frame(values, feature_set, values.index.max())
        days = {(d - values.index[0]).days for d in frame.index}
        assert not days & {30 + k for k in lags}
        assert not frame[[f"lag_{k}" for k in lags]].isna().any().any()


def test_leakage_guard_and_calendar_requirement():
    with pytest.raises(features.LeakageError):
        features.feature_frame(SERIES, "core", "2025-01-01")
    with pytest.raises(ValueError):
        features.feature_frame(SERIES.dropna(), "core", SERIES.index.max())


@pytest.mark.parametrize("feature_set", ["core", "long"])
def test_every_cutoff_uses_only_known_outcomes_and_past_data(feature_set):
    for cutoff in pd.date_range("2024-01-01", "2026-10-26", freq="35D"):
        rows = features.training_rows(SERIES, feature_set, cutoff)
        assert rows.index.max() + pd.Timedelta(days=14) <= cutoff
        changed = scramble_after(SERIES, cutoff)
        pd.testing.assert_frame_equal(rows, features.training_rows(changed, feature_set, cutoff))
        original = features.cutoff_row(SERIES, feature_set, cutoff)
        other = features.cutoff_row(changed, feature_set, cutoff)
        assert (original is None and other is None) or original.equals(other)


def test_flags_and_daily_levels_up_to_a_cutoff_ignore_later_readings():
    readings = s.readings_from(SERIES.loc["2025-01-01":"2025-04-30"])
    readings = readings.assign(station_id="a", source_file="x", conflicting=False)
    readings.loc[readings.index[40], "depth_m"] += 30  # an earlier spike
    cutoff = pd.Timestamp("2025-02-28")
    later = readings["measured_at"] >= cutoff + pd.Timedelta(days=1)
    changed = readings.copy()
    changed.loc[later, "depth_m"] = np.random.default_rng(3).uniform(-5, 300, later.sum())
    one = daily_levels(flag_readings(readings), cutoff)
    two = daily_levels(flag_readings(changed), cutoff)
    pd.testing.assert_frame_equal(one, two)


# ---------------------------------------------------------------- benchmarks
def test_benchmarks():
    values = s.series("2024-01-01", "2026-03-01", noise=0.0)
    expected = values["2025-01-19"] - values["2025-01-05"]
    assert benchmarks.same_period_last_year(values, "2026-01-05") == pytest.approx(expected)
    assert benchmarks.persistence(values, "2026-01-05") == 0
    values["2025-01-19"] = np.nan
    assert benchmarks.same_period_last_year(values, "2026-01-05") is None
    assert benchmarks.same_period_last_year(values, "2024-06-03") is None
    leap = s.series("2027-01-01", "2028-03-30", noise=0.0)
    assert benchmarks.same_period_last_year(leap, "2028-02-29") == pytest.approx(
        leap["2027-03-14"] - leap["2027-02-28"])


# ---------------------------------------------------------------- periods
@pytest.mark.parametrize("name,first,last_target", [
    ("development", "2023-01-01", "2025-03-31"), ("calibration", "2025-04-01", "2025-12-31"),
    ("evaluation", "2026-01-01", "2026-11-27")])
def test_monday_cutoffs_and_purged_boundaries(name, first, last_target):
    cutoffs = bt.weekly_cutoffs(SERIES, name, 0)
    assert cutoffs and all(c.weekday() == 0 for c in cutoffs)
    assert min(cutoffs) >= pd.Timestamp(first)
    assert max(cutoffs) + pd.Timedelta(days=14) <= pd.Timestamp(last_target)
    following = max(cutoffs) + pd.Timedelta(days=7)
    if following + pd.Timedelta(days=7) <= SERIES.index.max():
        assert following + pd.Timedelta(days=14) > pd.Timestamp(last_target)


def test_cutoffs_need_both_levels_and_are_not_moved():
    values = SERIES.copy()
    values["2026-02-02"] = np.nan  # a Monday
    values["2026-03-16"] = np.nan  # the target of Monday 2026-03-02
    cutoffs = bt.weekly_cutoffs(values, "evaluation", 0)
    for day in ("2026-02-02", "2026-03-02", "2026-02-03", "2026-03-03"):
        assert pd.Timestamp(day) not in cutoffs


@pytest.fixture(scope="module")
def evaluated():
    config = s.config(feature_set=["core", "long"])
    return config, evaluation.evaluate_station(SERIES, s.readings_from(SERIES), config,
                                               SERIES.index.max(), [19.0, 19.5])


def test_results_respect_every_boundary(evaluated):
    config, result = evaluated
    for name, table in result["results"].items():
        scored = bt.scored(table)
        assert len(scored)
        assert (scored["last_training_target_day"] <= scored["cutoff"]).all()
        assert (scored["training_rows"] >= config["min_training_rows"]).all()
        bt.require_period(table, name)
    early = result["results"]["development"]
    assert (early.loc[early["status"] == bt.TOO_FEW_ROWS, "training_rows"] < 150).all()
    assert (early["status"] == bt.TOO_FEW_ROWS).any()


@pytest.mark.parametrize("cutoff", ["2024-09-02", "2025-06-02", "2026-04-06"])
def test_prediction_at_a_cutoff_ignores_later_data(cutoff):
    config = s.config()
    params = bt.grid(config)[0]
    name = {"2024": "development", "2025": "calibration", "2026": "evaluation"}[cutoff[:4]]
    changed = scramble_after(SERIES, cutoff)
    pick = lambda table: table.set_index("cutoff").loc[pd.Timestamp(cutoff)]  # noqa: E731
    original = pick(bt.run_period(SERIES, name, params, config))
    other = pick(bt.run_period(changed, name, params, config))
    assert original["status"] == bt.SCORED
    assert original["predicted_change_m"] == other["predicted_change_m"]
    assert original["training_rows"] == other["training_rows"]


def test_selection_reads_development_data_only(evaluated):
    config, result = evaluated
    with pytest.raises(bt.PeriodError):
        bt.select_configuration(SERIES, config)
    changed = scramble_after(SERIES, "2025-03-31")
    selection, _ = bt.select_configuration(bt.period_series(changed, "development"), config)
    assert selection == result["selection"]
    assert selection["last_common_cutoff"] <= "2025-03-17"


def test_selection_compares_identical_cutoffs_and_prefers_simpler_on_ties():
    config = s.config(feature_set=["core", "long"], n_estimators=[0])  # every model predicts alike
    selection, tables = bt.select_configuration(
        bt.period_series(SERIES, "development"), config)
    counts = [set(bt.scored(t)["cutoff"]) for t in tables]
    assert selection["common_cutoffs"] == len(set.intersection(*counts)) < len(counts[0])
    assert selection["chosen"]["feature_set"] == "core"


def test_interval_reads_calibration_errors_only(evaluated):
    config, result = evaluated
    calibration = result["results"]["calibration"]
    final = result["results"]["evaluation"]
    with pytest.raises(bt.PeriodError):
        intervals.prediction_interval(final, final, config)
    with pytest.raises(bt.PeriodError):
        intervals.error_quantiles(final, True)
    with pytest.raises(bt.PeriodError):
        intervals.prediction_interval(calibration, calibration, config)


def test_gate_reads_evaluation_results_only(evaluated):
    config, result = evaluated
    for name in ("development", "calibration"):
        with pytest.raises(bt.PeriodError):
            bt.release_gate(result["results"][name], config)


def test_long_lags_dropped_only_when_rows_are_too_few():
    params = {"feature_set": "long", "max_depth": 2, "n_estimators": 5, "learning_rate": 0.1}
    short = s.series("2025-01-01", "2025-07-15")
    assert evaluation.resolve_feature_set(short, params, 160, short.index.max()) == {
        **params, "feature_set": "core"}
    assert evaluation.resolve_feature_set(SERIES, params, 150, SERIES.index.max()) == params


# ---------------------------------------------------------------- gate
def gate_for(actual, predicted, count=40):
    config = s.config()
    return bt.release_gate(s.results("evaluation", s.mondays("2026-01-05", count), actual,
                                     predicted), config)


def test_gate_pass_and_ratio_threshold():
    passed = gate_for(1.0, 0.5)
    assert passed["outcome"] == "passed" and passed["ratio"] == pytest.approx(0.5)
    assert passed["skill"] == pytest.approx(0.5)
    assert passed["ratio_interval"] == pytest.approx([0.5, 0.5])
    assert gate_for(1.0, 0.05)["outcome"] == "passed"      # ratio 0.95
    assert gate_for(1.0, 0.049)["outcome"] == "failed"     # ratio 0.951
    worse = gate_for(1.0, -0.5)
    assert worse["outcome"] == "failed" and "ratio 1.500" in worse["reason"]


def test_gate_needs_fifteen_non_overlapping_windows():
    few = gate_for(1.0, 0.5, count=28)   # weekly cutoffs: 14 windows
    assert few["outcome"] == "failed" and "14 non-overlapping" in few["reason"]
    assert gate_for(1.0, 0.5, count=29)["outcome"] == "passed"


def test_gate_near_zero_persistence_is_undefined_and_flagged():
    flat = gate_for(0.001, 0.0005)
    assert flat["outcome"] == "failed" and flat["flag_for_review"]
    assert flat["ratio"] is None and flat["skill"] is None and flat["ratio_interval"] is None
    assert "near zero" in flat["reason"]


def test_bootstrap_is_deterministic_and_brackets_a_mixed_result():
    random = np.random.default_rng(5)
    table = s.results("evaluation", s.mondays("2026-01-05", 40), random.normal(0, 1, 40),
                      random.normal(0, 0.3, 40))
    config = s.config()
    low, high = bt.block_bootstrap_ratio(table, config)
    assert [low, high] == bt.block_bootstrap_ratio(table, config)
    assert low < bt.error_metrics(table)["ratio"] < high


@pytest.mark.parametrize("latest,change,largest,expected", [
    (2.0, -2.0, 10.0, True), (2.0, -1.9, 10.0, False), (20.0, 3.01, 2.0, True),
    (20.0, 3.0, 2.0, False), (20.0, -3.01, 2.0, True), (20.0, 99.0, None, False)])
def test_implausible_output(latest, change, largest, expected):
    assert bt.implausible(latest, change, largest, 1.5) is expected


def test_largest_observed_change_is_past_only():
    changed = scramble_after(SERIES, "2025-01-01")
    assert (bt.largest_observed_change(SERIES, "2025-01-01")
            == bt.largest_observed_change(changed, "2025-01-01"))


# ---------------------------------------------------------------- intervals
def interval_for(n_calibration, spread=1.0, evaluation_scale=1.0):
    config = s.config()
    random = np.random.default_rng(2)
    calibration = s.results("calibration", s.mondays("2025-04-07", n_calibration),
                            random.normal(0, spread, n_calibration), 0.0)
    final = s.results("evaluation", s.mondays("2026-01-05", 40),
                      np.linspace(-2, 2, 40) * evaluation_scale, 0.0)
    return calibration, final, intervals.prediction_interval(calibration, final, config)


def test_interval_unavailable_below_thirty_errors():
    _, _, result = interval_for(29)
    assert not result["available"] and result["lower_offset_m"] is None
    assert result["evaluation_coverage"] is None and "29" in result["reason"]


def test_interval_uses_calibration_quantiles_and_checks_coverage():
    calibration, final, result = interval_for(35)
    errors = intervals.errors(calibration)
    coverage = result["evaluation_coverage"]
    assert coverage is not None
    if result["available"]:
        assert result["lower_offset_m"] == pytest.approx(np.quantile(errors, 0.1))
        assert result["upper_offset_m"] == pytest.approx(np.quantile(errors, 0.9))
    _, _, too_wide = interval_for(35, evaluation_scale=0.01)
    assert not too_wide["available"] and too_wide["evaluation_coverage"] == 1.0
    _, _, too_narrow = interval_for(35, evaluation_scale=50)
    assert not too_narrow["available"] and too_narrow["evaluation_coverage"] < 0.7


def test_interval_available_when_coverage_is_in_range():
    config = s.config()
    calibration = s.results("calibration", s.mondays("2025-04-07", 35),
                            np.linspace(-1, 1, 35), 0.0)
    final = s.results("evaluation", s.mondays("2026-01-05", 40), np.linspace(-1, 1, 40), 0.0)
    result = intervals.prediction_interval(calibration, final, config)
    assert result["available"]
    assert (result["lower_offset_m"], result["upper_offset_m"]) == pytest.approx((-0.8, 0.8))
    quantiles = intervals.error_quantiles(calibration, True)
    assert quantiles["n"] == 35 and len(quantiles["quantiles"]) == 19
    assert list(quantiles["quantiles"])[0] == "P05"
    assert intervals.error_quantiles(calibration, False) is None
    assert intervals.error_quantiles(calibration.iloc[:29], True) is None  # CT-05 O1
    assert intervals.error_quantiles(calibration.iloc[:30], True)["n"] == 30


# ---------------------------------------------------------------- identity (R03)
IDENTITY = dict(scope="single_station", station_id="st_a", training_subset_fingerprint="f",
                source_md5s=["b", "a"], cleaning_config_version="c",
                feature_config_version="f1", model_config_version="m1", params={"d": 2},
                seed=1, training_cutoff="2026-01-01", code_version="abc")


def test_model_id_is_stable_and_sensitive_to_each_part():
    base = model.model_version_id(**IDENTITY)
    assert base.startswith("mv_") and len(base) == 27
    assert model.model_version_id(**{**IDENTITY, "source_md5s": ["a", "b"]}) == base
    for key, value in [("station_id", "st_b"), ("seed", 2), ("params", {"d": 3}),
                       ("training_cutoff", "2026-01-02"), ("code_version", "abd"),
                       ("training_subset_fingerprint", "g"), ("source_md5s", ["a"]),
                       ("cleaning_config_version", "c2")]:
        assert model.model_version_id(**{**IDENTITY, key: value}) != base, key
    with pytest.raises(ValueError):
        model.model_version_id(**{**IDENTITY, "station_id": None})


def test_two_single_station_models_from_the_same_files_differ():
    rows = features.training_rows(SERIES, "core", "2026-01-05")
    one = model.training_subset_fingerprint({"st_a": rows})
    two = model.training_subset_fingerprint({"st_b": rows})
    assert one != two
    assert model.model_version_id(**{**IDENTITY, "training_subset_fingerprint": one}) != (
        model.model_version_id(**{**IDENTITY, "station_id": "st_b",
                                  "training_subset_fingerprint": two}))


def test_training_is_reproducible():
    rows = features.training_rows(SERIES, "core", "2026-01-05")
    config = s.config()
    params = bt.grid(config)[0]
    one = model.train(rows, params, config["fixed_params"], 42).save_raw("json")
    two = model.train(rows, params, config["fixed_params"], 42).save_raw("json")
    assert bytes(one) == bytes(two)


def test_plateau_diagnostic_partitions_every_scored_cutoff(evaluated):
    _, result = evaluated
    for name, split in result["plateau"].items():
        total = split["all_official"]["cutoffs"]
        assert total == split["plateau_involved"]["cutoffs"] + split["without_plateau"]["cutoffs"]
        assert split["all_official"]["mae_xgb_m"] == pytest.approx(
            result["metrics"][name]["mae_xgb_m"])


def test_failed_gate_publishes_no_prediction(evaluated):
    config, result = evaluated
    outlook, warning, _ = evaluation.live_outlook_and_warning(
        SERIES, result["selection"]["chosen"],
        {"outcome": "failed", "reason": "Did not beat persistence", "skill": -0.1},
        {"available": False}, config, SERIES.index.max())
    assert not outlook["available"] and outlook["predicted_change_m"] is None
    assert outlook["predicted_depth_m"] is None
    assert outlook["unavailable_reason"] == "Did not beat persistence"
    assert warning["forecast"]["state"] == "unavailable"
    assert warning["forecast_evidence"] is None
    # The decision-table wording is the warning's label.
    assert warning["label"] == watch.decide(warning["observed"]["state"], "unavailable")["label"]
    assert warning["output_note"] == "local evaluation output; not published"


def test_passed_gate_gives_forecast_and_interval_only_when_supported(evaluated):
    config, result = evaluated
    gate = {"outcome": "passed", "reason": "ok", "skill": 0.2}
    params = result["selection"]["chosen"]
    outlook, warning, _ = evaluation.live_outlook_and_warning(
        SERIES, params, gate, {"available": False}, config, SERIES.index.max())
    assert outlook["available"] and outlook["interval_lo_m"] is None
    assert warning["forecast_evidence"] is not None
    with_interval, _, _ = evaluation.live_outlook_and_warning(
        SERIES, params, gate,
        {"available": True, "lower_offset_m": -1.0, "upper_offset_m": 2.0}, config,
        SERIES.index.max())
    assert with_interval["interval_hi_m"] - with_interval["interval_lo_m"] == pytest.approx(3)


def test_stale_input_gives_insufficient_data(evaluated):
    config, result = evaluated
    _, warning, _ = evaluation.live_outlook_and_warning(
        SERIES, result["selection"]["chosen"],
        {"outcome": "failed", "reason": "x", "skill": None}, {"available": False}, config,
        SERIES.index.max() + pd.Timedelta(days=8))
    assert warning["status"] == "insufficient_data" and warning["stale"]
