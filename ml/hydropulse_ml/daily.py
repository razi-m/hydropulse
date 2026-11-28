"""Daily levels, gaps, staleness and monthly coverage (TRD section 5.1). Pure functions.

Days are IST calendar days. A day without an ``ok`` reading has no daily level;
nothing is filled in. Every function takes an explicit ``as_of`` date and
ignores later data.
"""

import numpy as np
import pandas as pd

from .validation import OK

STALE_AFTER_DAYS = 7
DAILY_COLUMNS = ["station_id", "day", "median_depth_m", "n_readings", "n_flagged"]
GAP_COLUMNS = ["station_id", "gap_start", "gap_end", "missing_days"]
MONTH_COLUMNS = ["station_id", "month", "valid_days", "days_in_period", "coverage"]
STAT_COLUMNS = ["station_id", "readings", "ok_readings", "first_measured_at", "last_measured_at",
                "valid_days", "span_days", "span_coverage", "longest_gap_days",
                "longest_gap_start", "longest_gap_end", "days_since_last", "is_stale"]


def up_to(readings: pd.DataFrame, as_of) -> pd.DataFrame:
    """Readings measured on or before the ``as_of`` day."""
    end = pd.Timestamp(as_of).normalize() + pd.Timedelta(days=1)
    return readings[readings["measured_at"] < end]


def daily_levels(readings: pd.DataFrame, as_of) -> pd.DataFrame:
    """Median of ``ok`` readings per station and day, with reading counts."""
    frame = up_to(readings, as_of)
    frame = frame.assign(day=frame["measured_at"].dt.normalize(),
                         ok=frame["quality_flag"] == OK)
    ok = (frame[frame["ok"]].groupby(["station_id", "day"])["depth_m"]
          .agg(median_depth_m="median", n_readings="size"))
    flagged = frame[~frame["ok"]].groupby(["station_id", "day"]).size().rename("n_flagged")
    result = ok.join(flagged, how="left").fillna({"n_flagged": 0}).reset_index()
    result["n_flagged"] = result["n_flagged"].astype("int64")
    return result[DAILY_COLUMNS]


def gaps(daily: pd.DataFrame) -> pd.DataFrame:
    """Runs of missing days between a station's first and last valid day."""
    frame = daily[["station_id", "day"]].sort_values(["station_id", "day"])
    previous = frame.groupby("station_id")["day"].shift()
    missing = (frame["day"] - previous).dt.days - 1
    rows = missing > 0
    result = pd.DataFrame({
        "station_id": frame.loc[rows, "station_id"],
        "gap_start": previous[rows] + pd.Timedelta(days=1),
        "gap_end": frame.loc[rows, "day"] - pd.Timedelta(days=1),
        "missing_days": missing[rows].astype("int64"),
    }, columns=GAP_COLUMNS)
    return result.reset_index(drop=True)


def station_statistics(readings: pd.DataFrame, daily: pd.DataFrame, station_ids,
                       as_of) -> pd.DataFrame:
    """One row per station, including stations without any valid reading.

    ``first_measured_at`` and ``last_measured_at`` come from ``ok`` readings.
    A station is stale when its last valid day is more than seven days before
    ``as_of``; a station without a valid reading is stale.
    """
    as_of = pd.Timestamp(as_of).normalize()
    frame = up_to(readings, as_of)
    result = pd.DataFrame(index=pd.Index(sorted(station_ids), name="station_id"))
    result["readings"] = frame.groupby("station_id").size()
    ok = frame[frame["quality_flag"] == OK].groupby("station_id")["measured_at"]
    result["ok_readings"] = ok.size()
    result[["readings", "ok_readings"]] = result[["readings", "ok_readings"]].fillna(0).astype(int)
    result["first_measured_at"] = ok.min()
    result["last_measured_at"] = ok.max()
    by_station = daily[daily["day"] <= as_of].groupby("station_id")["day"]
    result["valid_days"] = by_station.size()
    result["valid_days"] = result["valid_days"].fillna(0).astype(int)
    result["span_days"] = ((by_station.max() - by_station.min()).dt.days + 1).astype("Int64")
    result["span_coverage"] = (result["valid_days"] / result["span_days"]).astype("float64")

    found = gaps(daily[daily["day"] <= as_of])
    longest = (found.sort_values(["station_id", "missing_days", "gap_start"],
                                 ascending=[True, False, True])
               .drop_duplicates("station_id").set_index("station_id"))
    result["longest_gap_days"] = longest["missing_days"]
    has_data = result["valid_days"] > 0
    result.loc[has_data, "longest_gap_days"] = result.loc[has_data, "longest_gap_days"].fillna(0)
    result["longest_gap_days"] = result["longest_gap_days"].astype("Int64")
    result["longest_gap_start"] = longest["gap_start"]
    result["longest_gap_end"] = longest["gap_end"]
    result["days_since_last"] = (as_of - by_station.max()).dt.days.astype("Int64")
    result["is_stale"] = ~(result["days_since_last"].le(STALE_AFTER_DAYS).fillna(False)
                           .astype(bool))
    return result.reset_index()[STAT_COLUMNS]


def monthly_coverage(daily: pd.DataFrame, as_of) -> pd.DataFrame:
    """Valid days per calendar month, from a station's first valid month to ``as_of``.

    The denominator counts calendar days up to ``as_of``, so the first month is
    counted in full and the final month only up to ``as_of``. Months with no
    valid day are listed with zero.
    """
    as_of = pd.Timestamp(as_of).normalize()
    frame = daily[daily["day"] <= as_of]
    if frame.empty:
        return pd.DataFrame(columns=MONTH_COLUMNS)
    counts = frame.groupby(["station_id", frame["day"].dt.to_period("M").rename("month")]).size()
    first = frame.groupby("station_id")["day"].min().dt.to_period("M")
    last_month = as_of.to_period("M")
    months = [pd.period_range(start, last_month, freq="M") for start in first]
    index = pd.MultiIndex.from_arrays(
        [np.repeat(first.index.to_numpy(), [len(m) for m in months]),
         pd.PeriodIndex([p for m in months for p in m], freq="M")],
        names=["station_id", "month"])
    result = counts.reindex(index, fill_value=0).rename("valid_days").reset_index()
    days = result["month"].dt.days_in_month
    result["days_in_period"] = days.where(result["month"] != last_month, as_of.day)
    result["coverage"] = result["valid_days"] / result["days_in_period"]
    result["month"] = result["month"].astype(str)
    return result[MONTH_COLUMNS]
