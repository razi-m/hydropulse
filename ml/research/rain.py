"""Rainfall from IMD 0.25 degree daily grids, and cutoff-safe rainfall features.

A value labelled day D is treated as usable only after day D has ended, plus a
one-day lag: features for a groundwater cutoff t use rain up to t - 1. This is
conservative under either day-boundary convention. Missing rain stays missing.
"""

import calendar
from pathlib import Path

import numpy as np
import pandas as pd

N_LAT, N_LON = 129, 135
LAT = 6.5 + 0.25 * np.arange(N_LAT)
LON = 66.5 + 0.25 * np.arange(N_LON)
NO_DATA = -999.0
PAST_WINDOWS = ((1, 3), (4, 7), (8, 14), (15, 30), (31, 60))
ISSUE_LAG_DAYS = 1
MIN_COMPLETENESS = 0.8


class RainError(ValueError):
    """A grid file doesn't have the published layout, or holds impossible values."""


def read_year(path: Path, year: int) -> np.ndarray:
    """``(days, lat, lon)`` array in millimetres with NaN where there is no data."""
    days = 366 if calendar.isleap(year) else 365
    data = np.fromfile(path, dtype="<f4")
    if data.size != days * N_LAT * N_LON:
        raise RainError(f"{path.name}: {data.size} values, expected {days} x {N_LAT} x {N_LON}")
    cube = data.reshape(days, N_LAT, N_LON).astype("float64")
    cube[np.isclose(cube, NO_DATA)] = np.nan
    finite = cube[np.isfinite(cube)]
    if finite.size and (finite.min() < 0 or finite.max() > 2000):
        raise RainError(f"{path.name}: values outside 0-2000 mm")
    return cube


def nearest_cell(latitude: float, longitude: float) -> tuple[int, int]:
    if not (LAT[0] - 0.125 <= latitude <= LAT[-1] + 0.125
            and LON[0] - 0.125 <= longitude <= LON[-1] + 0.125):
        raise RainError(f"point outside the grid: {latitude}, {longitude}")
    return int(np.abs(LAT - latitude).argmin()), int(np.abs(LON - longitude).argmin())


def cell_series(files: dict, cells: set, fence: pd.Timestamp) -> dict:
    """``{(i, j): daily series}`` up to ``fence`` from ``{year: path}``."""
    pieces = {cell: [] for cell in cells}
    for year in sorted(files):
        if year > fence.year:
            continue
        cube = read_year(files[year], year)
        index = pd.date_range(f"{year}-01-01", periods=len(cube), freq="D")
        for i, j in cells:
            pieces[(i, j)].append(pd.Series(cube[:, i, j], index=index))
    return {cell: pd.concat(parts).loc[:fence] for cell, parts in pieces.items() if parts}


def window_sum(rain: pd.Series, first: int, last: int) -> pd.Series:
    """For each day t: rain from t-last to t-first inclusive, scaled for small gaps."""
    width = last - first + 1
    need = int(np.ceil(MIN_COMPLETENESS * width))
    mean = rain.rolling(width, min_periods=need).mean()
    return mean.shift(first) * width


def past_features(rain: pd.Series) -> pd.DataFrame:
    """Rain known at each cutoff day t (all ending at t - ``ISSUE_LAG_DAYS`` or earlier)."""
    assert PAST_WINDOWS[0][0] >= ISSUE_LAG_DAYS
    index = pd.date_range(rain.index.min(), rain.index.max() + pd.Timedelta(days=1), freq="D")
    rain = rain.reindex(index)
    return pd.DataFrame({f"rain_{a}_{b}": window_sum(rain, a, b) for a, b in PAST_WINDOWS})


def oracle_features(rain: pd.Series) -> pd.DataFrame:
    """DIAGNOSTIC ONLY: rain observed after the cutoff. Never usable in a forecast."""
    return pd.DataFrame({
        "oracle_rain_1_7": window_sum(rain, 0, 6).shift(-7),
        "oracle_rain_8_14": window_sum(rain, 0, 6).shift(-14)})


def seasonal_anomaly(rain: pd.Series, window: int = 90) -> pd.Series:
    """Rain over the last ``window`` days minus the mean of the same span in earlier years.

    Only earlier years of the loaded record enter the comparison; with none, NaN.
    """
    total = window_sum(rain, ISSUE_LAG_DAYS, ISSUE_LAG_DAYS + window - 1)
    years = [total.shift(365 * k) for k in (1, 2, 3)]
    prior = pd.concat(years, axis=1).mean(axis=1)
    return total - prior
