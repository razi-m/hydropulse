"""M1B-R2 leakage checks on synthetic series."""

import numpy as np
import pandas as pd

from research import residual


def series():
    index = pd.date_range("2020-01-01", "2024-12-31")
    noise = np.random.default_rng(0).normal(0, 0.05, len(index))
    return pd.Series(10 + np.sin(2 * np.pi * index.day_of_year / 365.25) + noise, index=index)


def test_baseline_uses_only_years_before_the_issue_day():
    full = series()
    t0 = pd.Timestamp("2023-06-05")
    changed = full.copy()
    changed.loc["2023-01-01":] += np.arange(len(changed.loc["2023-01-01":]))
    assert residual.seasonal_baseline(full, t0) == residual.seasonal_baseline(changed, t0)
    assert residual.seasonal_baseline(full.loc[:"2022-12-31"], t0) \
        == residual.seasonal_baseline(full, t0)


def test_baseline_missing_without_history():
    assert np.isnan(residual.seasonal_baseline(series(), "2020-06-01"))


def test_training_never_sees_targets_after_the_refit_cutoff():
    full = series()
    days = pd.date_range("2021-01-01", "2024-12-16")
    table = pd.DataFrame({
        "station_id": "a", "day": days, "target_day": days + pd.Timedelta(days=14),
        "x": np.arange(len(days), dtype=float),
        "target": (full.shift(-14) - full).reindex(days).to_numpy()})
    table = residual.add_baseline(table, {"a": full})
    config = {"development_fence": "2024-12-31", "horizon_days": 14,
              "first_cutoff": "2023-01-02", "refit_every_cutoffs": 4, "min_training_rows": 100,
              "seed": 42, "xgb_fixed": {"nthread": 1},
              "xgb_absolute": {"objective": "reg:absoluteerror", "n_estimators": 5}}
    wanted = table[table["day"].dt.weekday == 0]
    predictions, fits = residual.backtest(table, wanted, ["x"], config)
    assert all(f["last_training_target"] <= f["cutoff"] for f in fits)
    later = table.copy()
    later.loc[later["target_day"] > "2024-06-01", "target"] = 99.0
    again, _ = residual.backtest(later, wanted, ["x"], config)
    early = predictions["day"] <= "2024-06-01"
    assert np.allclose(predictions.loc[early, residual.MODEL], again.loc[early, residual.MODEL])
