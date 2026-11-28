"""M1B-02: benchmarks for the day-14 change. Pure functions."""

import pandas as pd

from .feasibility import HORIZON_DAYS


def persistence(series: pd.Series, cutoff) -> float:
    """No change."""
    return 0.0


def same_period_last_year(series: pd.Series, cutoff) -> float | None:
    """The 14-day change that started on the same calendar date one year earlier.

    Both daily levels must exist; nothing is substituted. 29 February maps to
    28 February.
    """
    cutoff = pd.Timestamp(cutoff)
    start = cutoff - pd.DateOffset(years=1)
    end = start + pd.Timedelta(days=HORIZON_DAYS)
    first, last = series.get(start), series.get(end)
    if first is None or last is None or pd.isna(first) or pd.isna(last):
        return None
    return float(last - first)
