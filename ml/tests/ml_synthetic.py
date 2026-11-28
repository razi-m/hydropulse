"""Synthetic daily series and configuration for T-ML. Not real station data."""

import copy

import numpy as np
import pandas as pd

from hydropulse_ml.m1b_run import load_config

START, END = "2022-10-01", "2026-11-27"


def series(start=START, end=END, seed=1, noise=0.05, gaps=()):
    """Seasonal depth with noise; ``gaps`` are (first, last) day pairs to blank."""
    index = pd.date_range(start, end, freq="D")
    random = np.random.default_rng(seed)
    season = 3.0 * np.sin(2 * np.pi * (index.day_of_year.to_numpy() - 60) / 365.25)
    walk = np.cumsum(random.normal(0, noise, len(index)))
    result = pd.Series(20 + season + walk, index=index)
    for first, last in gaps:
        result.loc[first:last] = np.nan
    return result


def readings_from(values: pd.Series) -> pd.DataFrame:
    """Four ``ok`` readings a day around each daily value."""
    rows = []
    for day, value in values.dropna().items():
        for hour, offset in ((0, -0.01), (6, 0.0), (12, 0.0), (18, 0.01)):
            rows.append((day + pd.Timedelta(hours=hour), value + offset))
    frame = pd.DataFrame(rows, columns=["measured_at", "depth_m"])
    frame["quality_flag"] = "ok"
    return frame


def config(**grid):
    """The committed configuration with a tiny grid and few bootstrap replicates."""
    result = copy.deepcopy(load_config())
    result["grid"] = {"feature_set": ["core"], "max_depth": [2], "learning_rate": [0.1],
                      "n_estimators": [20], **grid}
    result["bootstrap"]["replicates"] = 200
    return result


def results(period, cutoffs, actual, predicted):
    """A hand-made backtest table."""
    cutoffs = pd.to_datetime(cutoffs)
    n = len(cutoffs)
    expand = lambda v: np.full(n, v, dtype=float) if np.isscalar(v) else np.asarray(v, float)  # noqa: E731
    return pd.DataFrame({
        "period": period, "cutoff": cutoffs, "target_day": cutoffs + pd.Timedelta(days=14),
        "status": "scored", "training_rows": 200, "last_training_target_day": cutoffs,
        "latest_depth_m": 20.0, "actual_change_m": expand(actual),
        "predicted_change_m": expand(predicted), "persistence_change_m": 0.0,
        "last_year_change_m": np.nan, "implausible": False,
    })


def mondays(start, count):
    return pd.date_range(start, periods=count, freq="W-MON")
