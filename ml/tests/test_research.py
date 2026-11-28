"""M1B-R tests: fence, leakage, rainfall handling, eligibility and metrics."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from research import data, forecasts, metrics, rain, run

CONFIG = json.loads((Path(data.__file__).parent / "protocol.json").read_text(encoding="utf-8"))


def small_config(**changes):
    return {**CONFIG, "min_training_rows": 200, "min_station_cutoffs": 10,
            "refit_every_cutoffs": 8, **changes}


def synthetic(stations=4, start="2021-01-01", end="2024-12-31", seed=1):
    index = pd.date_range(start, end, freq="D")
    daily, rainfall = {}, {}
    for n in range(stations):
        rng = np.random.default_rng(seed + n)
        wet = index.month.isin([6, 7, 8, 9])
        r = pd.Series(np.where(rng.random(len(index)) < np.where(wet, 0.4, 0.03),
                               rng.gamma(1.5, 12, len(index)), 0.0), index=index)
        level = 20 + np.cumsum(0.03 - 0.004 * r.shift(3, fill_value=0).to_numpy()
                               + rng.normal(0, 0.02, len(index)))
        daily[f"st_{n}"] = pd.Series(level, index=index)
        rainfall[f"st_{n}"] = r
    return daily, rainfall


@pytest.fixture(scope="module")
def study():
    daily, rainfall = synthetic()
    config = small_config()
    table = forecasts.build_table(daily, rainfall, config)
    return daily, rainfall, config, table, forecasts.backtest(table, daily, config)


# ------------------------------------------------------------------ fence and leakage
def test_loader_applies_the_fence(tmp_path):
    path = tmp_path / "daily.csv"
    pd.DataFrame({"station_id": "a", "day": pd.date_range("2024-12-25", "2025-01-05"),
                  "median_depth_m": 1.0}).to_csv(path, index=False)
    assert data.load_daily(path)["a"].index.max() == data.DEVELOPMENT_FENCE
    with pytest.raises(data.FenceError):
        data.load_daily(path, "2025-01-01")
    assert len(data.availability(path, 2025)["a"]) == 5


def test_data_after_the_fence_is_refused():
    daily, rainfall = synthetic(1, end="2025-01-10")
    with pytest.raises(data.FenceError):
        forecasts.build_table(daily, rainfall, small_config())
    with pytest.raises(data.FenceError):
        data.development_summary(daily["st_0"])


def test_training_never_sees_later_targets(study):
    results = study[4]
    assert (results["last_training_target_day"] <= results["cutoff"]).all()
    assert (results["target_day"] <= data.DEVELOPMENT_FENCE).all()
    assert results["cutoff"].dt.weekday.eq(0).all()


def test_poisoned_future_changes_no_deployable_prediction(study):
    daily, rainfall, config, _, results = study
    after = pd.Timestamp("2023-09-04")
    bad_daily = {k: v.where(v.index <= after, v + 500) for k, v in daily.items()}
    bad_rain = {k: v.where(v.index < after, 900.0) for k, v in rainfall.items()}
    other = forecasts.backtest(forecasts.build_table(bad_daily, bad_rain, config),
                               bad_daily, config)
    keys = ["station_id", "cutoff"]
    a = results[results["cutoff"] <= after].set_index(keys)
    b = other[other["cutoff"] <= after].set_index(keys).loc[a.index]
    deployable = [m for m in ("persistence", "damped_trend", "climatology", "last_year",
                              "ridge_level", "ridge_rain", "xgb_level", "xgb_rain",
                              "xgb_abs_level", "xgb_abs_rain")]
    pd.testing.assert_frame_equal(a[deployable], b[deployable])
    assert not np.allclose(a["ridge_oracle"], b["ridge_oracle"])  # the oracle does look ahead


def test_oracle_features_are_never_in_deployable_models():
    for kind in ("level", "rain"):
        assert not set(forecasts.feature_list(kind, CONFIG)) & set(CONFIG["oracle_features"])
    assert set(CONFIG["oracle_features"]) <= set(forecasts.feature_list("oracle", CONFIG))


def test_all_fitted_methods_are_scored_on_identical_rows(study):
    results = study[4]
    assert results[list(metrics.FITTED) + ["persistence", "damped_trend"]].notna().all().all()


def test_rerun_is_identical(study):
    daily, _, config, table, results = study
    pd.testing.assert_frame_equal(results, forecasts.backtest(table, daily, config))


def test_informative_rain_is_detected(study):
    summary = metrics.summarise(study[4], study[2]).set_index("method")
    assert summary.loc["ridge_rain", "pooled_ratio"] < summary.loc["ridge_level", "pooled_ratio"]


# ------------------------------------------------------------------ rainfall
def test_past_windows_end_before_the_cutoff():
    r = pd.Series(np.arange(100.0), index=pd.date_range("2022-01-01", periods=100))
    features = rain.past_features(r)
    t = r.index[70]
    assert features.loc[t, "rain_1_3"] == pytest.approx(69 + 68 + 67)
    assert features.loc[t, "rain_4_7"] == pytest.approx(66 + 65 + 64 + 63)
    changed = r.copy()
    changed[t:] = 1000.0
    pd.testing.assert_series_equal(features.loc[t], rain.past_features(changed).loc[t])
    ahead = rain.oracle_features(r)
    assert ahead.loc[t, "oracle_rain_1_7"] == pytest.approx(sum(range(71, 78)))
    assert ahead.loc[t, "oracle_rain_8_14"] == pytest.approx(sum(range(78, 85)))


def test_missing_rain_is_not_zero():
    r = pd.Series(1.0, index=pd.date_range("2022-01-01", periods=60))
    r.iloc[30:40] = np.nan
    assert np.isnan(rain.window_sum(r, 1, 7).iloc[40])
    r.iloc[30:40] = 1.0
    r.iloc[35] = np.nan  # one of seven missing: scaled, not zero filled
    assert rain.window_sum(r, 1, 7).iloc[40] == pytest.approx(7.0)


def test_season_anomaly_uses_earlier_years_only():
    index = pd.date_range("2021-01-01", "2023-12-31")
    r = pd.Series(np.where(index.year == 2023, 2.0, 1.0), index=index)
    anomaly = rain.seasonal_anomaly(r)
    assert np.isnan(anomaly.loc["2021-06-01"])
    assert anomaly.loc["2023-07-01"] == pytest.approx(90.0)


def grid(path, year, value=1.0):
    days = 366 if year % 4 == 0 else 365
    cube = np.full((days, rain.N_LAT, rain.N_LON), value, dtype="<f4")
    cube[:, 0, 0] = rain.NO_DATA
    cube[1, 2, 3] = 42.0
    cube.tofile(path)
    return path


def test_grid_layout(tmp_path):
    cube = rain.read_year(grid(tmp_path / "a.grd", 2024), 2024)
    assert cube.shape == (366, 129, 135) and np.isnan(cube[0, 0, 0]) and cube[1, 2, 3] == 42
    series = rain.cell_series({2024: tmp_path / "a.grd"}, {(2, 3)},
                              pd.Timestamp("2024-01-10"))[(2, 3)]
    assert len(series) == 10 and series.iloc[1] == 42
    with pytest.raises(rain.RainError, match="expected"):
        rain.read_year(tmp_path / "a.grd", 2023)
    with pytest.raises(rain.RainError, match="outside"):
        rain.read_year(grid(tmp_path / "b.grd", 2023, -5.0), 2023)
    assert rain.nearest_cell(6.5, 66.5) == (0, 0)
    assert rain.nearest_cell(17.5432, 78.3802) == (44, 48)
    with pytest.raises(rain.RainError):
        rain.nearest_cell(0.0, 0.0)


def test_years_after_the_fence_are_not_opened(tmp_path):
    files = {2024: grid(tmp_path / "a.grd", 2024), 2025: tmp_path / "absent.grd"}
    assert rain.cell_series(files, {(1, 1)}, pd.Timestamp("2024-12-31"))


# ------------------------------------------------------------------ eligibility
def test_eligibility_tiers():
    daily, _ = synthetic(3)
    daily["st_1"] = daily["st_1"].round(0) * 0 + 5.0  # flat
    meta = pd.DataFrame({"display_name": ["a", "b", "c"], "district": "MEDCHAL",
                         "pilot_district": True, "shared_coords": [False, False, True]},
                        index=["st_0", "st_1", "st_2"])
    full = set(pd.date_range("2025-01-01", "2026-12-31"))
    table = data.eligibility(daily, meta, {k: full for k in daily},
                             {k: full for k in daily}).set_index("station_id")
    assert table["pool"].tolist() == [True, False, False]
    assert bool(table.loc["st_0", "target_candidate"])
    assert table.loc["st_0", "calibration_cutoffs_2025"] >= 30
    short = data.eligibility(daily, meta, {}, {}).set_index("station_id")
    assert short.loc["st_0", "pool"] and not short.loc["st_0", "target_candidate"]


# ------------------------------------------------------------------ metrics
def errors_table(model_scale, stations=5, weeks=104, seed=3):
    rng = np.random.default_rng(seed)
    cutoffs = pd.date_range("2023-01-02", periods=weeks, freq="W-MON")
    rows = []
    for n in range(stations):
        actual = rng.normal(0, 1, weeks)
        rows.append(pd.DataFrame({
            "station_id": f"s{n}", "cutoff": cutoffs, "actual": actual,
            "persistence": 0.0,
            "m": actual - model_scale * np.abs(actual) * rng.uniform(0.5, 1.5, weeks),
            "decline_threshold": 1.0}))
    return pd.concat(rows, ignore_index=True)


def test_station_and_pooled_ratios():
    table = errors_table(0.5)
    assert metrics.station_ratios(table, "m", 30).between(0.4, 0.6).all()
    value, low, high = metrics.pooled_ratio_interval(table, "m", "persistence", CONFIG)
    assert low <= value <= high < 1
    assert metrics.station_ratios(table, "m", 1000).empty


def test_gate_probability_behaves():
    table = errors_table(1.0)
    stations = sorted(table["station_id"].unique())
    null = metrics.gate_probability(table, "m", 1.0, stations, inner=100, replicates=300)
    good = metrics.gate_probability(table, "m", 0.7, stations, inner=100, replicates=300)
    assert 0 < null["per_station_pass"] < 0.5 < good["per_station_pass"]
    assert null["per_station_pass_with_interval"] <= null["per_station_pass"]
    assert null["any_station_passes"] >= null["per_station_pass"]
    assert null["blocks_per_evaluation"] == 11


def test_output_must_stay_under_the_research_folder(tmp_path):
    with pytest.raises(SystemExit):
        run.main(["--data", str(tmp_path), "--output", str(tmp_path / "x")])
