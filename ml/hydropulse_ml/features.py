"""M1B-01: feature rows with an explicit cutoff (TRD section 5.2). Pure functions.

Leakage guard: every row used at a cutoff is built from ``history(series, cutoff)``,
which holds no later day. A training target can therefore exist only if its day
is at or before the cutoff. Nothing is filled in: a row missing a required lag is
dropped.
"""

import numpy as np
import pandas as pd

from .feasibility import CORE_LAGS, HORIZON_DAYS, LONG_LAGS

FEATURE_SETS = {"core": CORE_LAGS, "long": CORE_LAGS + LONG_LAGS}
TARGET = "target_change_m"


class LeakageError(RuntimeError):
    """Data from after the cutoff reached a computation that must not see it."""


def history(series: pd.Series, cutoff) -> pd.Series:
    """The daily series up to and including the cutoff day."""
    return series.loc[:pd.Timestamp(cutoff)]


def feature_names(feature_set: str) -> list[str]:
    return [f"lag_{k}" for k in FEATURE_SETS[feature_set]] + [
        "change_7d", "change_14d", "doy_sin", "doy_cos", "days_since_previous"]


def feature_frame(series: pd.Series, feature_set: str, as_of) -> pd.DataFrame:
    """Features for every day of a gap-free calendar series ending at or before ``as_of``.

    ``days_since_previous`` counts the days from the previous valid daily median
    to the row's day. Rows missing any lag of the set are not returned.
    """
    if len(series) and series.index.max() > pd.Timestamp(as_of):
        raise LeakageError(f"series runs to {series.index.max().date()}, past {as_of}")
    if len(series) > 1 and not (series.index.to_series().diff().dropna()
                                == pd.Timedelta(days=1)).all():
        raise ValueError("series must be a gap-free daily calendar")
    columns = {f"lag_{k}": series.shift(k) for k in FEATURE_SETS[feature_set]}
    columns["change_7d"] = series - series.shift(7)
    columns["change_14d"] = series - series.shift(14)
    angle = 2 * np.pi * series.index.day_of_year.to_numpy() / 365.25
    columns["doy_sin"] = pd.Series(np.sin(angle), index=series.index)
    columns["doy_cos"] = pd.Series(np.cos(angle), index=series.index)
    day = pd.Series(series.index, index=series.index)
    previous = day.where(series.notna()).ffill().shift(1)
    columns["days_since_previous"] = (day - previous).dt.days.astype("float64")
    frame = pd.DataFrame(columns, index=series.index)[feature_names(feature_set)]
    required = [f"lag_{k}" for k in FEATURE_SETS[feature_set]]
    return frame[frame[required].notna().all(axis=1)]


def training_rows(series: pd.Series, feature_set: str, cutoff) -> pd.DataFrame:
    """Rows whose outcome is known at the cutoff: ``target day <= cutoff``."""
    seen = history(series, cutoff)
    frame = feature_frame(seen, feature_set, cutoff)
    change = seen.shift(-HORIZON_DAYS) - seen
    frame = frame.assign(**{TARGET: change.reindex(frame.index)})
    return frame[frame[TARGET].notna()]


def cutoff_row(series: pd.Series, feature_set: str, cutoff) -> pd.DataFrame | None:
    """The single prediction row at the cutoff, or ``None`` if a lag is missing."""
    cutoff = pd.Timestamp(cutoff)
    frame = feature_frame(history(series, cutoff), feature_set, cutoff)
    return frame.loc[[cutoff]] if cutoff in frame.index else None
