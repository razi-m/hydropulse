"""Data feasibility counts for one station (TRD sections 5.2 and 5.3.1). Pure functions.

Counts only: no features are fitted, no model is trained and nothing is filled in.
A *row* for day ``t`` is usable when every required lag has a daily level and the
day ``t + 14`` has one too.
"""

import pandas as pd

HORIZON_DAYS = 14
CORE_LAGS = (0, 1, 2, 3, 7, 14)
LONG_LAGS = (21, 28)
OBSERVED_WINDOW_DAYS = 15
OBSERVED_MIN_VALID = 10
BASELINE_TOLERANCE_DAYS = 2
PERIODS = {
    # name: (first cutoff, last target; None means the latest valid day)
    "development": ("2023-01-01", "2025-03-31"),
    "calibration": ("2025-04-01", "2025-12-31"),
    "evaluation": ("2026-01-01", None),
}


def calendar_series(station_daily: pd.DataFrame) -> pd.Series:
    """Daily medians on a gap-free calendar index; missing days stay missing."""
    series = station_daily.set_index("day")["median_depth_m"].sort_index()
    if series.empty:
        return series
    return series.reindex(pd.date_range(series.index.min(), series.index.max(), freq="D"))


def row_availability(series: pd.Series) -> pd.DataFrame:
    """Per cutoff day: whether the lags and the target exist."""
    valid = series.notna()

    def lags_present(lags):
        present = pd.Series(True, index=series.index)
        for lag in lags:
            present &= valid.shift(lag, fill_value=False)
        return present

    core = lags_present(CORE_LAGS)
    return pd.DataFrame({
        "core": core,
        "with_long_lags": core & lags_present(LONG_LAGS),
        "target": valid.shift(-HORIZON_DAYS, fill_value=False),
    }, index=series.index)


def _in_period(index: pd.DatetimeIndex, name: str, latest: pd.Timestamp):
    first, last = PERIODS[name]
    last = latest if last is None else pd.Timestamp(last)
    target = index + pd.Timedelta(days=HORIZON_DAYS)
    return (index >= pd.Timestamp(first)) & (target <= last)


def non_overlapping(cutoffs: list, gap_days: int = HORIZON_DAYS) -> list:
    """Greedy selection of cutoffs at least ``gap_days`` apart (TRD overlap rule)."""
    chosen: list = []
    for cutoff in sorted(cutoffs):
        if not chosen or (cutoff - chosen[-1]).days >= gap_days:
            chosen.append(cutoff)
    return chosen


def training_row_report(series: pd.Series, thresholds=(100, 150, 200, 365)) -> dict:
    """Usable rows per period and the training rows available at key cutoffs.

    Training rows at cutoff ``c`` are usable rows whose target day is ``<= c``.
    Weekly cutoffs are counted every seven days from each period's first day
    (the TRD does not fix the weekday); each needs core lags and a target.
    """
    if series.empty:
        return {}
    availability = row_availability(series)
    latest = series.last_valid_index()
    result: dict = {"latest_valid_day": str(latest.date())}
    for variant in ("core", "with_long_lags"):
        usable = availability[variant] & availability["target"]
        days = usable.index[usable]
        targets = days + pd.Timedelta(days=HORIZON_DAYS)
        periods = {}
        for name, (first, _) in PERIODS.items():
            inside = days[_in_period(days, name, latest)]
            weekly = [d for d in inside if (d - pd.Timestamp(first)).days % 7 == 0]
            by_anchor = [len([d for d in inside
                              if (d - pd.Timestamp(first)).days % 7 == offset])
                         for offset in range(7)]
            periods[name] = {
                "daily_rows": len(inside),
                "weekly_cutoffs_range_over_weekdays": [min(by_anchor), max(by_anchor)],
                "weekly_cutoffs": len(weekly),
                "non_overlapping_windows": len(non_overlapping(weekly)),
                "training_rows_at_period_start": int((targets <= pd.Timestamp(first)).sum()),
            }
        reached = {str(n): (str(targets.sort_values()[n - 1].date()) if len(targets) >= n else None)
                   for n in thresholds}
        result[variant] = {"usable_rows": len(days), "periods": periods,
                           "first_cutoff_with_training_rows": reached}
    return result


def observed_window_report(series: pd.Series) -> tuple[pd.DataFrame, dict]:
    """Completeness of ``[t0 - 14, t0]`` and baseline availability for each valid ``t0``.

    Only cutoffs with a full 15-day calendar window since the first reading are
    counted.
    """
    if series.empty:
        return pd.DataFrame(columns=["valid_days_in_window", "cutoffs"]), {}
    valid = series.notna()
    counts = valid.astype(int).rolling(OBSERVED_WINDOW_DAYS,
                                       min_periods=OBSERVED_WINDOW_DAYS).sum()
    baseline = pd.Series(False, index=series.index)
    for offset in range(-BASELINE_TOLERANCE_DAYS, BASELINE_TOLERANCE_DAYS + 1):
        baseline |= valid.shift(HORIZON_DAYS + offset, fill_value=False)
    eligible = valid & counts.notna()
    complete = eligible & (counts >= OBSERVED_MIN_VALID)
    distribution = (counts[eligible].astype(int).value_counts().sort_index()
                    .rename_axis("valid_days_in_window").rename("cutoffs").reset_index())

    def share(mask, base):
        return round(float(mask.sum() / base.sum()), 4) if base.sum() else None

    by_year = {str(year): {"cutoffs": int(group.sum()),
                           "share_passing": share(complete[group.index] & baseline[group.index],
                                                  group)}
               for year, group in eligible.groupby(eligible.index.year)}
    summary = {
        "cutoffs": int(eligible.sum()),
        "share_complete": share(complete, eligible),
        "share_with_baseline": share(baseline & eligible, eligible),
        "share_passing_both": share(complete & baseline, eligible),
        "by_year": by_year,
    }
    return distribution, summary
