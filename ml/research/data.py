"""M1B-R data access with a development fence.

Water-level values after the fence are never returned. Later years are visible
only as day counts (availability), through ``availability``.
"""

from pathlib import Path

import numpy as np
import pandas as pd

DEVELOPMENT_FENCE = pd.Timestamp("2024-12-31")
DEV_FIRST_CUTOFF = pd.Timestamp("2023-01-02")
HORIZON = 14
PILOT_DISTRICTS = ("HYDERABAD", "MEDCHAL", "RANGA REDDY", "RANGAREDDY")
EXCLUDED = ("st_7e3f920ee0df",)


class FenceError(ValueError):
    """Data after the development fence was requested or found."""


def load_daily(path: Path, fence: pd.Timestamp = DEVELOPMENT_FENCE) -> dict:
    """``{station_id: calendar series of daily median depth}``, ending at or before the fence."""
    fence = pd.Timestamp(fence)
    if fence > DEVELOPMENT_FENCE:
        raise FenceError(f"development data may not extend past {DEVELOPMENT_FENCE.date()}")
    parts = []
    for chunk in pd.read_csv(path, usecols=["station_id", "day", "median_depth_m"],
                             parse_dates=["day"], chunksize=200_000):
        parts.append(chunk[chunk["day"] <= fence])
    table = pd.concat(parts, ignore_index=True)
    out = {}
    for station, group in table.groupby("station_id"):
        s = group.set_index("day")["median_depth_m"].sort_index()
        out[station] = s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="D"))
    return out


def availability(path: Path, year: int) -> dict:
    """``{station_id: set of days with a daily level}`` for one year. No values are read."""
    table = pd.read_csv(path, usecols=["station_id", "day"], parse_dates=["day"])
    table = table[table["day"].dt.year == year]
    return {station: set(group["day"]) for station, group in table.groupby("station_id")}


def stations(path: Path) -> pd.DataFrame:
    table = pd.read_csv(path).set_index("id")
    key = (table["source_latitude"].round(4).astype(str) + "|"
           + table["source_longitude"].round(4).astype(str))
    table["shared_coords"] = key.map(key.value_counts()) > 1
    table["pilot_district"] = table["district"].str.upper().isin(PILOT_DISTRICTS)
    return table


def monday_cutoffs(first: pd.Timestamp, last_target: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(first, last_target - pd.Timedelta(days=HORIZON), freq="W-MON")


def calibration_cutoffs(days: set, year: int = 2025, lags=(0, 1, 3, 7, 14)) -> int:
    """Mondays of ``year`` with every lag and the target present (availability only)."""
    mondays = monday_cutoffs(pd.Timestamp(year, 1, 1), pd.Timestamp(year, 12, 31))
    return sum(all(m - pd.Timedelta(days=k) in days for k in lags)
               and m + pd.Timedelta(days=HORIZON) in days for m in mondays)


def development_summary(series: pd.Series, lags=(0, 1, 3, 7, 14)) -> dict:
    """Eligibility facts computed from development data only."""
    if series.index.max() > DEVELOPMENT_FENCE:
        raise FenceError("series extends past the development fence")
    valid = series.dropna()
    step = series.diff().dropna().abs()
    ordered = np.sort(valid.to_numpy())
    band = ((np.searchsorted(ordered, ordered + 0.1, "right") - np.arange(len(ordered))).max()
            / len(ordered)) if len(ordered) else np.nan
    ok = series.notna()
    usable = ok.copy()
    for lag in lags[1:]:
        usable &= ok.shift(lag, fill_value=False)
    usable &= ok.shift(-HORIZON, fill_value=False)
    mondays = monday_cutoffs(DEV_FIRST_CUTOFF, DEVELOPMENT_FENCE)
    return {
        "first_day": valid.index.min() if len(valid) else pd.NaT,
        "valid_days": int(len(valid)),
        "flat_share": float((step <= 0.0101).mean()) if len(step) else np.nan,
        "densest_band_share": float(band),
        "dev_cutoffs": int(usable.reindex(mondays, fill_value=False).sum()),
    }


POOL_RULES = {"min_valid_days": 365, "max_flat_share": 0.5, "min_dev_cutoffs": 40}
TARGET_RULES = {"min_calibration_cutoffs": 30, "min_days_2026": 297,
                "max_densest_band_share": 0.15}


def eligibility(daily: dict, meta: pd.DataFrame, days_2025: dict, days_2026: dict) -> pd.DataFrame:
    """One row per station: development facts, availability counts and tier flags."""
    rows = []
    for station, series in daily.items():
        facts = development_summary(series)
        info = meta.loc[station]
        row = {"station_id": station, "name": info["display_name"], "district": info["district"],
               "pilot_district": bool(info["pilot_district"]),
               "shared_coords": bool(info["shared_coords"]), **facts,
               "calibration_cutoffs_2025": calibration_cutoffs(days_2025.get(station, set())),
               "days_present_2026": len(days_2026.get(station, set()))}
        row["pool"] = bool(
            not row["shared_coords"] and station not in EXCLUDED
            and row["valid_days"] >= POOL_RULES["min_valid_days"]
            and row["flat_share"] < POOL_RULES["max_flat_share"]
            and row["dev_cutoffs"] >= POOL_RULES["min_dev_cutoffs"])
        row["target_candidate"] = bool(
            row["pool"] and row["pilot_district"]
            and row["calibration_cutoffs_2025"] >= TARGET_RULES["min_calibration_cutoffs"]
            and row["days_present_2026"] >= TARGET_RULES["min_days_2026"]
            and row["densest_band_share"] < TARGET_RULES["max_densest_band_share"])
        rows.append(row)
    return pd.DataFrame(rows).sort_values("station_id").reset_index(drop=True)
