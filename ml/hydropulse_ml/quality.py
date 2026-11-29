"""Station quality screening for the pilot areas. Pure functions, evidence only.

Nothing here changes a reading, a cleaning threshold, a warning rule,
eligibility or a station note. Every threshold in ``THRESHOLDS`` is a screening
heuristic of this diagnostic and is **not approved**; the cleaning rules and the
Watch rule are reused unchanged.

No forecast or model error is computed here.

A screening flag says "look at this series", never "this sensor is faulty", and
the absence of flags never verifies a station: one source cannot confirm local
conditions.
"""

import re
from collections import Counter

import numpy as np
import pandas as pd

from . import audit, daily, feasibility, watch
from .validation import CONFLICTING, OK, QUALITY_FLAGS

THRESHOLDS = {
    "recent_days": 90,
    "year_days": 365,
    "low_coverage_365d": 0.75,
    "long_gap_days": 30,
    "recent_missing_of_28": 5,
    "stuck_run_days": 7.0,
    "stuck_max_break_hours": 24,
    "dense_band_share": 0.15,
    "near_shallowest_share": 0.05,
    "step_min_m": 1.0,
    "step_typical_multiple": 10.0,
    "persist_window_days": 7,
    "persist_min_days": 3,
    "persist_share": 0.7,
    "gap_shift_min_gap_days": 7,
    "gap_shift_m": 5.0,
    "coarse_share": 0.95,
    "flag_share": 0.05,
    "six_hour_share": 0.95,
    "four_per_day_share": 0.8,
    "seasonal_shift_m": 10.0,
    "seasonal_min_month_days": 15,
    "seasonal_min_common_months": 6,
    "alias_min_common_days": 180,
    "alias_equal_tolerance_m": 0.005,
    "alias_equal_share": 0.5,
    "alias_level_corr": 0.99,
    "alias_change_corr": 0.9,
    "alias_offset_std_m": 0.02,
    "alias_min_range_m": 0.2,
    # Watch review
    "dominant_step_share": 0.7,
    "sparse_endpoint_readings": 2,
    "recent_gap_before_t0_days": 28,
    "noise_ratio": 1.0,
    "weak_reference_n": 50,
    "weak_reference_years": 3,
    "neighbours": 5,
}

NO_CONCERN = "no data-quality concern found by automated checks"
CANNOT_ASSESS = "cannot assess"


def rounded(value, digits=4):
    """A JSON-safe rounded float, or ``None``."""
    if value is None or pd.isna(value):
        return None
    return round(float(value), digits) + 0.0


def day_text(value):
    return None if value is None or pd.isna(value) else str(pd.Timestamp(value).date())


def _share(part, whole, digits=4):
    return rounded(part / whole, digits) if whole else None


# --- coverage and gaps -------------------------------------------------------

def coverage_metrics(series: pd.Series, as_of) -> dict:
    """Coverage, staleness and gaps of one gap-free daily calendar series."""
    as_of = pd.Timestamp(as_of).normalize()
    series = series.loc[:as_of]
    valid = series.dropna()
    if valid.empty:
        return {"valid_days": 0, "first_valid_day": None, "last_valid_day": None,
                "days_since_last": None, "is_stale": True}
    first, last = valid.index[0], valid.index[-1]
    span = (as_of - first).days + 1

    def window(days):
        start = as_of - pd.Timedelta(days=days - 1)
        return int(((valid.index >= start) & (valid.index <= as_of)).sum())

    steps = valid.index.to_series().diff().dt.days.dropna() - 1
    gaps = steps[steps > 0]
    longest = int(gaps.max()) if len(gaps) else 0
    longest_end = gaps.idxmax() - pd.Timedelta(days=1) if longest else None
    since = (as_of - last).days
    result = {
        "valid_days": len(valid),
        "first_valid_day": day_text(first),
        "last_valid_day": day_text(last),
        "days_since_last": since,
        "is_stale": since > daily.STALE_AFTER_DAYS,
        "span_coverage": _share(len(valid), span),
        "coverage_28d": _share(window(28), 28),
        "coverage_90d": _share(window(90), 90),
        "coverage_365d": _share(window(THRESHOLDS["year_days"]), THRESHOLDS["year_days"]),
        "missing_of_28": 28 - window(28),
        "longest_gap_days": longest,
        "longest_gap_start": day_text(longest_end - pd.Timedelta(days=longest - 1))
        if longest else None,
        "longest_gap_end": day_text(longest_end),
        "gaps_over_7_days": int((gaps > 7).sum()),
        "gaps_over_30_days": int((gaps > THRESHOLDS["long_gap_days"]).sum()),
    }
    for year in range(first.year, as_of.year + 1):
        end = min(pd.Timestamp(year, 12, 31), as_of)
        days = (end - pd.Timestamp(year, 1, 1)).days + 1
        result[f"coverage_{year}"] = _share(int((valid.index.year == year).sum()), days)
    return result


# --- repeated readings and flat or floor behaviour ---------------------------

def identical_runs(readings: pd.DataFrame) -> pd.DataFrame:
    """Runs of consecutive ``ok`` readings with the same value (to 0.001 m).

    A break longer than ``stuck_max_break_hours`` ends a run.
    """
    ok = readings[readings["quality_flag"] == OK].sort_values("measured_at")
    columns = ["start", "end", "readings", "depth_m", "days"]
    if ok.empty:
        return pd.DataFrame(columns=columns)
    value = ok["depth_m"].round(3)
    breaks = (ok["measured_at"].diff()
              > pd.Timedelta(hours=THRESHOLDS["stuck_max_break_hours"]))
    group = (value.ne(value.shift()) | breaks).cumsum()
    runs = ok.assign(value=value, group=group).groupby("group").agg(
        start=("measured_at", "first"), end=("measured_at", "last"),
        readings=("measured_at", "size"), depth_m=("value", "first"))
    runs["days"] = (runs["end"] - runs["start"]).dt.total_seconds() / 86400
    return runs[columns].reset_index(drop=True)


def repeat_metrics(readings: pd.DataFrame, as_of) -> dict:
    runs = identical_runs(readings)
    if runs.empty:
        return {"identical_consecutive_share": None, "longest_identical_run_days": None,
                "longest_identical_run_readings": None, "stuck_runs": 0, "stuck_runs_recent": 0}
    as_of = pd.Timestamp(as_of).normalize()
    longest = runs.sort_values(["days", "start"], ascending=[False, True]).iloc[0]
    stuck = runs[runs["days"] >= THRESHOLDS["stuck_run_days"]]
    recent = stuck[stuck["end"] >= as_of - pd.Timedelta(days=THRESHOLDS["recent_days"])]
    total = int(runs["readings"].sum())
    return {
        "identical_consecutive_share": _share(total - len(runs), total - 1),
        "longest_identical_run_days": rounded(longest["days"], 2),
        "longest_identical_run_readings": int(longest["readings"]),
        "longest_identical_run_start": day_text(longest["start"]),
        "longest_identical_run_depth_m": rounded(longest["depth_m"], 3),
        "stuck_runs": len(stuck),
        "stuck_runs_recent": len(recent),
    }


def plateau_metrics(station_daily: pd.DataFrame, as_of) -> dict:
    """The M1A audit's densest 0.1 m band and unchanged-day runs (reused)."""
    report = audit.depth_report(station_daily, as_of)
    if not report:
        return {}
    band, same = report["densest_band"], report["unchanged_days"]
    return {
        "min_depth_m": report["min_m"], "median_depth_m": report["median_m"],
        "max_depth_m": report["max_m"], "latest_depth_m": report["latest_depth_m"],
        "latest_depth_percentile": report["latest_percentile_all_days"],
        "dense_band_low_m": band["low_m"], "dense_band_high_m": band["high_m"],
        "dense_band_share": band["share_of_valid_days"],
        "dense_band_share_shallower": band["share_of_days_shallower"],
        "dense_band_longest_run_days": band["longest_consecutive_days"],
        "unchanged_day_share": same["share"],
        "unchanged_longest_run_days": same["longest_run_days"],
    }


# --- discontinuities ---------------------------------------------------------

def abrupt_steps(series: pd.Series) -> pd.DataFrame:
    """Large changes between adjacent calendar days, whatever the 5 m reading rule did.

    A step is large when it is at least ``step_min_m`` and at least
    ``step_typical_multiple`` times the station's median absolute daily step. It
    persists when the medians of the days before and from the step differ by at
    least ``persist_share`` of it, in the same direction.
    """
    steps = series.diff()
    absolute = steps.abs()
    typical = absolute.median()
    floor = THRESHOLDS["step_min_m"]
    if pd.notna(typical):
        floor = max(floor, THRESHOLDS["step_typical_multiple"] * typical)
    rows = []
    window, minimum = THRESHOLDS["persist_window_days"], THRESHOLDS["persist_min_days"]
    for day in steps.index[(absolute.round(6) >= round(floor, 6)).fillna(False)]:
        before = series.loc[day - pd.Timedelta(days=window):day - pd.Timedelta(days=1)].dropna()
        after = series.loc[day:day + pd.Timedelta(days=window - 1)].dropna()
        persists = None
        if len(before) >= minimum and len(after) >= minimum:
            shift = after.median() - before.median()
            persists = bool(shift * steps[day] > 0
                            and abs(shift) >= THRESHOLDS["persist_share"] * abs(steps[day]))
        rows.append({"day": day, "change_m": float(steps[day]), "persists": persists})
    return pd.DataFrame(rows, columns=["day", "change_m", "persists"])


def step_metrics(series: pd.Series, as_of) -> dict:
    as_of = pd.Timestamp(as_of).normalize()
    series = series.loc[:as_of]
    found = abrupt_steps(series)
    recent = found[found["day"] >= as_of - pd.Timedelta(days=THRESHOLDS["recent_days"])] \
        if len(found) else found
    absolute = series.diff().abs()
    valid = series.dropna()
    gap = valid.index.to_series().diff().dt.days - 1
    across = valid.diff()[(gap > THRESHOLDS["gap_shift_min_gap_days"])
                          & (valid.diff().abs() >= THRESHOLDS["gap_shift_m"])]
    return {
        "median_abs_daily_step_m": rounded(absolute.median()),
        "p99_abs_daily_step_m": rounded(absolute.quantile(0.99)),
        "max_abs_daily_step_m": rounded(absolute.max()),
        "abrupt_steps": len(found),
        "abrupt_steps_recent": len(recent),
        "persistent_shifts": int(found["persists"].eq(True).sum()),
        "persistent_shifts_recent": int(recent["persists"].eq(True).sum()),
        "largest_abrupt_step_day": day_text(found.loc[found["change_m"].abs().idxmax(), "day"])
        if len(found) else None,
        "gap_level_shifts": len(across),
        "largest_gap_level_shift_m": rounded(across.loc[across.abs().idxmax()], 3)
        if len(across) else None,
    }


# --- precision, duplicates, sampling, flags ----------------------------------

def decimal_places(text: str) -> int:
    """Significant decimals of a source number string; exponents count from the value."""
    text = text.strip()
    if "e" in text.lower():
        text = f"{float(text):.10f}"
    if "." not in text:
        return 0
    return len(text.split(".", 1)[1].rstrip("0"))


def precision_metrics(raw_values) -> dict:
    """Quantisation of the source value strings."""
    values = [v for v in raw_values]
    if not values:
        return {"values": 0}
    places = Counter(decimal_places(v) for v in values)
    numbers = np.unique(np.round(np.array([float(v) for v in values]), 6))
    steps = np.round(np.diff(numbers), 6)
    total = len(values)
    return {
        "values": total,
        "share_integer": _share(places[0], total),
        "share_le_1_decimal": _share(places[0] + places[1], total),
        "share_le_2_decimals": _share(places[0] + places[1] + places[2], total),
        "max_decimals": max(places),
        "distinct_values": int(len(numbers)),
        "smallest_distinct_step_m": rounded(steps.min(), 6) if len(steps) else None,
    }


def duplicate_metrics(parsed: pd.DataFrame, tolerance_m: float = 0.01) -> dict:
    """Repeated station-and-timestamp keys in one file's parsed rows, for one station."""
    sizes = parsed.groupby("measured_at")["depth_m"].agg(["size", "min", "max"])
    repeated = sizes[sizes["size"] > 1]
    conflicting = (repeated["max"] - repeated["min"]).round(6) > tolerance_m
    return {"duplicate_timestamps": len(repeated),
            "duplicate_rows_removed": int((repeated["size"] - 1).sum()),
            "conflicting_timestamps": int(conflicting.sum())}


def flag_metrics(readings: pd.DataFrame, as_of) -> dict:
    as_of = pd.Timestamp(as_of).normalize()
    counts = readings["quality_flag"].value_counts()
    total = len(readings)
    recent = readings[readings["measured_at"]
                      >= as_of - pd.Timedelta(days=THRESHOLDS["recent_days"])]
    result = {"readings": total, "ok_readings": int(counts.get(OK, 0)),
              "flag_share": _share(total - counts.get(OK, 0), total),
              "flag_share_recent": _share(int((recent["quality_flag"] != OK).sum()), len(recent))}
    for flag in QUALITY_FLAGS:
        if flag != OK:
            result[f"n_{flag}"] = int(counts.get(flag, 0))
    result.setdefault(f"n_{CONFLICTING}", 0)
    return result


def sampling_metrics(readings: pd.DataFrame, as_of) -> dict:
    """Regularity of the recorded clock, overall and over the last year."""
    as_of = pd.Timestamp(as_of).normalize()
    result = {}
    year = readings[readings["measured_at"]
                    > as_of - pd.Timedelta(days=THRESHOLDS["year_days"] - 1)]
    for suffix, frame in (("", readings), ("_365d", year)):
        times = frame["measured_at"].sort_values()
        on_hour = times.dt.minute == 0
        per_day = times.dt.normalize().value_counts()
        result.update({
            f"share_on_00_06_12_18{suffix}":
                _share(int((on_hour & times.dt.hour.isin(audit.SYNOPTIC_HOURS)).sum()),
                       len(times)),
            f"share_on_03_09_15_21{suffix}":
                _share(int((on_hour & times.dt.hour.isin((3, 9, 15, 21))).sum()), len(times)),
            f"share_intervals_6h{suffix}":
                _share(int((times.diff() == pd.Timedelta(hours=6)).sum()), len(times) - 1),
            f"median_readings_per_day{suffix}": rounded(per_day.median(), 1),
            f"share_days_4_readings{suffix}": _share(int((per_day == 4).sum()), len(per_day)),
            f"share_days_1_reading{suffix}": _share(int((per_day == 1).sum()), len(per_day)),
            f"share_days_over_4_readings{suffix}":
                _share(int((per_day > 4).sum()), len(per_day)),
        })
    ok = readings[readings["quality_flag"] == OK]
    by_day = ok.groupby(ok["measured_at"].dt.normalize())["depth_m"]
    result["latest_day_ok_readings"] = int(by_day.size().iloc[-1]) if len(ok) else 0
    ranges = (by_day.max() - by_day.min())[by_day.size() > 1]
    result["median_within_day_range_m"] = rounded(ranges.median())
    result["p95_within_day_range_m"] = rounded(ranges.quantile(0.95))
    return result


# --- seasonal consistency ----------------------------------------------------

def monthly_medians(series: pd.Series) -> pd.DataFrame:
    """Median per year (rows) and calendar month, for months with enough valid days."""
    valid = series.dropna()
    grouped = valid.groupby([valid.index.year, valid.index.month])
    table = grouped.median()[grouped.size() >= THRESHOLDS["seasonal_min_month_days"]]
    table.index.names = ["year", "month"]
    return table.unstack("month") if len(table) else pd.DataFrame()


def seasonal_metrics(series: pd.Series) -> dict:
    """Same-month differences between years and agreement of the yearly shapes."""
    table = monthly_medians(series)
    result = {"months_with_enough_days": int(table.count().sum()) if len(table) else 0,
              "max_same_month_between_year_range_m": None, "min_year_pair_correlation": None,
              "year_pairs_compared": 0}
    if len(table) < 2:
        return result
    spread = (table.max() - table.min())[table.count() >= 2]
    result["max_same_month_between_year_range_m"] = rounded(spread.max(), 3)
    correlations = []
    years = list(table.index)
    for i, first in enumerate(years):
        for second in years[i + 1:]:
            pair = table.loc[[first, second]].dropna(axis=1)
            if pair.shape[1] < THRESHOLDS["seasonal_min_common_months"]:
                continue
            a, b = pair.iloc[0].to_numpy(), pair.iloc[1].to_numpy()
            if a.std() == 0 or b.std() == 0:
                continue
            correlations.append(float(np.corrcoef(a, b)[0, 1]))
    if correlations:
        result["min_year_pair_correlation"] = rounded(min(correlations), 3)
        result["year_pairs_compared"] = len(correlations)
    return result


# --- aliases -----------------------------------------------------------------

def name_stem(name: str) -> str:
    """Lower-case name without a trailing series number or punctuation."""
    stem = re.sub(r"[_\s-]*\d+$", "", name.strip().lower())
    return re.sub(r"[^a-z0-9]+", "", stem) or name.strip().lower()


def metadata_aliases(stations: list[dict], pilot_ids) -> dict:
    """Shared 4-decimal coordinates (any station) and similar names (pilot)."""
    pilot_ids = set(pilot_ids)
    point, stem = {}, {}
    for station in stations:
        key = tuple(station["source_key"].split("|")[-2:])
        point.setdefault(key, []).append(station["id"])
        # Telemetry codes (TSGWD_1619) are identifiers, not place names.
        if station["id"] in pilot_ids and not station["display_name"].upper().startswith("TSGWD"):
            stem.setdefault(name_stem(station["display_name"]), []).append(station["id"])
    result = {i: {"shared_coordinates_with": [], "similar_name_with": []} for i in pilot_ids}
    for field, groups in (("shared_coordinates_with", point), ("similar_name_with", stem)):
        for members in groups.values():
            for identifier in members:
                if identifier in pilot_ids:
                    result[identifier][field] = sorted(m for m in members if m != identifier)
    return result


def series_aliases(levels: pd.DataFrame) -> list[dict]:
    """Pairs of daily series that are identical, offset copies or almost perfectly related.

    ``levels`` is a day-by-station table on a gap-free daily calendar. High
    correlation between neighbouring wells can be real; it is only a prompt to look.
    """
    ids = sorted(levels.columns)
    values = levels[ids].to_numpy(dtype=float)
    changes = np.vstack([np.full(len(ids), np.nan), np.diff(values, axis=0)])
    present = ~np.isnan(values)
    minimum = THRESHOLDS["alias_min_common_days"]

    def correlation(a, b):
        if len(a) < 2 or a.std() < 1e-9 or b.std() < 1e-9:
            return None
        return float(np.corrcoef(a, b)[0, 1])

    pairs = []
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            both = present[:, i] & present[:, j]
            common = int(both.sum())
            if common < minimum:
                continue
            a, b = values[both, i], values[both, j]
            difference = a - b
            equal = float((np.abs(difference) <= THRESHOLDS["alias_equal_tolerance_m"]).mean())
            level = correlation(a, b)
            moved = ~np.isnan(changes[:, i]) & ~np.isnan(changes[:, j])
            change = correlation(changes[moved, i], changes[moved, j])
            # An offset or equality claim between two flat series means little.
            varies = min(np.ptp(a), np.ptp(b)) >= THRESHOLDS["alias_min_range_m"]
            kinds = []
            if equal >= THRESHOLDS["alias_equal_share"] and varies:
                kinds.append("near_identical_values")
            elif difference.std() <= THRESHOLDS["alias_offset_std_m"] and varies:
                kinds.append("constant_offset_copy")
            if (level is not None and change is not None
                    and level >= THRESHOLDS["alias_level_corr"]
                    and change >= THRESHOLDS["alias_change_corr"]):
                kinds.append("highly_correlated")
            if kinds:
                pairs.append({"station_a": ids[i], "station_b": ids[j], "kinds": kinds,
                              "common_days": common, "equal_day_share": rounded(equal),
                              "median_offset_m": rounded(np.median(difference), 3),
                              "level_correlation": rounded(level),
                              "daily_change_correlation": rounded(change)})
    return pairs


# --- screening flags ---------------------------------------------------------

def screening_flags(m: dict) -> list[str]:
    """Names of the screening heuristics a station's metrics trip. Order is fixed."""
    t = THRESHOLDS
    value = lambda key, default=0: default if m.get(key) is None else m[key]  # noqa: E731
    if not value("valid_days"):
        return ["no_valid_data"]
    dense = value("dense_band_share") >= t["dense_band_share"]
    rules = {
        "stale": bool(m.get("is_stale")),
        "low_coverage_365d": value("coverage_365d", 1.0) < t["low_coverage_365d"],
        "long_gap": value("longest_gap_days") > t["long_gap_days"],
        "recent_missing_days": (not m.get("is_stale")
                                and value("missing_of_28") >= t["recent_missing_of_28"]),
        "stuck_run": value("stuck_runs") > 0,
        "stuck_run_recent": value("stuck_runs_recent") > 0,
        "dense_depth_band": dense,
        "near_shallowest_band": dense and value("dense_band_share_shallower", 1.0)
        <= t["near_shallowest_share"],
        "abrupt_daily_step": value("abrupt_steps") > 0,
        "persistent_level_shift": value("persistent_shifts") > 0,
        "persistent_shift_recent": value("persistent_shifts_recent") > 0,
        "level_shift_across_gap": value("gap_level_shifts") > 0,
        "coarse_precision": value("share_le_1_decimal") >= t["coarse_share"],
        "duplicate_timestamps": value("duplicate_timestamps") > 0,
        "conflicting_timestamps": value("conflicting_timestamps") > 0,
        "high_flag_share": value("flag_share") >= t["flag_share"],
        "irregular_sampling_365d": (
            value("share_on_00_06_12_18_365d", 1.0) < t["six_hour_share"]
            or value("share_days_4_readings_365d", 1.0) < t["four_per_day_share"]),
        "shared_coordinates": bool(m.get("shared_coordinates_with")),
        "similar_name": bool(m.get("similar_name_with")),
        "related_series": bool(m.get("related_series")),
        "large_between_year_difference":
            value("max_same_month_between_year_range_m") >= t["seasonal_shift_m"],
        "opposed_seasonal_shape": value("min_year_pair_correlation", 1.0) < 0,
        "single_reading_latest_day": (not m.get("is_stale")
                                      and value("latest_day_ok_readings", 2) == 1),
    }
    return [name for name, tripped in rules.items() if tripped]


# --- Watch review ------------------------------------------------------------

def reference_detail(series: pd.Series, t0, duration: int, change: float) -> dict:
    """The observed trigger's reference sample (rule reused), broken down by year."""
    t0 = pd.Timestamp(t0)
    values, years = watch.reference_changes(series, t0, t0, duration)
    seen = series.loc[:t0]
    # The same end days, in the rule's order, so each value can be dated.
    ends, used = [], set()
    boundary = pd.Timestamp(t0.year, 1, 1)
    for year in range(seen.index.min().year - 1, t0.year + 1):
        centre = watch._anchor(year, t0.month, t0.day)
        for offset in range(-watch.SEASON_HALF_WINDOW, watch.SEASON_HALF_WINDOW + 1):
            end = centre + pd.Timedelta(days=offset)
            first = seen.get(end - pd.Timedelta(days=duration))
            last = seen.get(end)
            if end >= boundary or end in used or first is None or last is None \
                    or pd.isna(first) or pd.isna(last):
                continue
            used.add(end)
            ends.append((end, float(last - first), min(year, t0.year - 1)))
    if [v for _, v, _ in ends] != values:
        raise ValueError("reference breakdown does not match the rule's reference sample")
    by_year = {}
    for season in sorted({s for _, _, s in ends}):
        group = [v for _, v, s in ends if s == season]
        by_year[str(season)] = {"values": len(group), "min_m": rounded(min(group), 3),
                                "median_m": rounded(np.median(group), 3),
                                "max_m": rounded(max(group), 3)}
    return {
        "n": len(values), "years": years, "by_season_year": by_year,
        "non_overlapping_windows": len(feasibility.non_overlapping(
            [e for e, _, _ in ends], duration)),
        "max_m": rounded(max(values), 3) if values else None,
        "median_m": rounded(np.median(values), 3) if values else None,
        "values_at_or_above_change": int(sum(round(v, 6) >= round(change, 6) for v in values)),
        "excess_over_max_m": rounded(change - max(values), 3) if values else None,
    }


def _trigger_summary(observed: watch.Observed) -> dict:
    t = observed.trigger
    return {"state": t.state, "change_m": rounded(t.change_m, 3),
            "percentile": rounded(t.percentile, 1), "reference_n": t.reference_n,
            "baseline_day": day_text(observed.baseline_day)}


def sensitivity(series: pd.Series, t0, duration: int) -> dict:
    """Would the unchanged rule still call it unusual with other endpoint days?"""
    t0 = pd.Timestamp(t0)
    earlier = []
    for back in (1, 2, 3):
        day = t0 - pd.Timedelta(days=back)
        if pd.isna(series.get(day, np.nan)):
            earlier.append({"t0": day_text(day), "state": "no daily level"})
            continue
        earlier.append({"t0": day_text(day),
                        **_trigger_summary(watch.observed_trigger(series, day))})
    baselines = []
    for offset in (-2, -1, 1, 2):
        base = t0 - pd.Timedelta(days=duration + offset)
        first = series.get(base, np.nan)
        length = (t0 - base).days
        if pd.isna(first):
            baselines.append({"baseline_day": day_text(base), "state": "no daily level"})
            continue
        change = float(series[t0] - first)
        values, years = watch.reference_changes(series, t0, t0, length)
        trigger = watch.classify(change, values, years)
        baselines.append({"baseline_day": day_text(base), "state": trigger.state,
                          "change_m": rounded(change, 3),
                          "percentile": rounded(trigger.percentile, 1)})
    return {"earlier_end_days": earlier, "other_baseline_days": baselines}


def _day_readings(readings: pd.DataFrame, day) -> list[dict]:
    day = pd.Timestamp(day)
    rows = readings[readings["measured_at"].dt.normalize() == day].sort_values("measured_at")
    return [{"measured_at": r.measured_at.strftime("%Y-%m-%d %H:%M"),
             "depth_m": rounded(r.depth_m, 3), "quality_flag": r.quality_flag}
            for r in rows.itertuples()]


def window_detail(readings: pd.DataFrame, series: pd.Series, baseline, t0) -> dict:
    """The days and readings between the baseline day and ``t0``, and what drives the change."""
    baseline, t0 = pd.Timestamp(baseline), pd.Timestamp(t0)
    change = float(series[t0] - series[baseline])
    part = series.loc[baseline:t0]
    inside = readings[(readings["measured_at"] >= baseline)
                      & (readings["measured_at"] < t0 + pd.Timedelta(days=1))]
    ok = inside[inside["quality_flag"] == OK].sort_values("measured_at")
    per_day = ok.groupby(ok["measured_at"].dt.normalize())["depth_m"]
    counts, spread = per_day.size(), per_day.max() - per_day.min()
    days = [{"day": day_text(d), "median_depth_m": rounded(v, 3),
             "ok_readings": int(counts.get(d, 0)),
             "within_day_range_m": rounded(spread.get(d, np.nan), 3)} for d, v in part.items()]

    # Steps between successive valid days (a step may span missing days).
    valid = part.dropna()
    steps = valid.diff().dropna()
    largest_day = steps.idxmax() if len(steps) else None
    largest = float(steps.max()) if len(steps) else None
    reading_steps = ok["depth_m"].diff()
    largest_reading = None
    if reading_steps.notna().any():
        label = reading_steps.idxmax()
        position = ok.index.get_loc(label)
        previous = ok.iloc[position - 1]
        current = ok.iloc[position]
        largest_reading = {
            "from": previous["measured_at"].strftime("%Y-%m-%d %H:%M"),
            "to": current["measured_at"].strftime("%Y-%m-%d %H:%M"),
            "change_m": rounded(reading_steps[label], 3),
            "share_of_change": rounded(reading_steps[label] / change, 3) if change else None,
        }
    return {
        "days": days,
        "missing_days_in_window": int(part.isna().sum()),
        "min_ok_readings_per_day": int(min((counts.get(d, 0) for d in valid.index), default=0)),
        "days_with_rise_over_0_05_m": int((steps < -0.05).sum()),
        "largest_daily_step": None if largest is None else {
            "to_day": day_text(largest_day), "change_m": rounded(largest, 3),
            "share_of_change": rounded(largest / change, 3) if change else None,
            "spans_missing_days": bool(
                (largest_day - valid.index[valid.index.get_loc(largest_day) - 1]).days > 1)},
        "largest_reading_step": largest_reading,
        "median_within_day_range_m": rounded(spread[counts > 1].median(), 3),
        "max_within_day_range_m": rounded(spread[counts > 1].max(), 3),
        "flagged_readings": int((inside["quality_flag"] != OK).sum()),
    }


def watch_review(warning: dict, readings: pd.DataFrame, series: pd.Series,
                 station: dict, neighbours: list[dict]) -> dict:
    """Review of one issued Watch. The issued record is read, never changed.

    ``station`` is the station's quality row (metrics and flags).
    """
    t = THRESHOLDS
    t0 = pd.Timestamp(warning["measurement_day"])
    series = series.loc[:t0]
    review = {"station_id": warning["station_id"], "issued": {
        k: warning.get(k) for k in (
            "measurement_day", "baseline_day", "latest_depth_m", "baseline_depth_m",
            "observed_change_m", "observed_duration_days", "observed_percentile",
            "observed_reference_n", "observed_reference_years", "observed_window_valid_days",
            "severity_band", "severity_capped", "evidence_band", "observed_evidence",
            "missing_days_28")}}
    observed = watch.observed_trigger(series, t0) if len(series) else None
    reproduced = bool(
        observed is not None and observed.baseline_day is not None
        and day_text(observed.baseline_day) == warning["baseline_day"]
        and abs(observed.trigger.change_m - warning["observed_change_m"]) <= 0.0015
        and observed.trigger.reference_n == warning["observed_reference_n"]
        and observed.trigger.state == "unusual")
    review["reproduced_from_publication"] = reproduced
    if not reproduced:
        review.update(classification=CANNOT_ASSESS, concerns=[],
                      reason="the issued observed trigger could not be reproduced")
        return review

    baseline, change = observed.baseline_day, observed.trigger.change_m
    window = window_detail(readings, series, baseline, t0)
    review["endpoint_readings"] = {"baseline_day": _day_readings(readings, baseline),
                                   "latest_day": _day_readings(readings, t0)}
    review["window"] = window
    review["reference"] = reference_detail(series, t0, observed.duration_days, change)
    review["sensitivity"] = sensitivity(series, t0, observed.duration_days)
    gaps = daily.gaps(pd.DataFrame({"station_id": warning["station_id"],
                                    "day": series.dropna().index}))
    last_gap = gaps.iloc[-1] if len(gaps) else None
    review["last_gap_before_latest_day"] = None if last_gap is None else {
        "start": day_text(last_gap["gap_start"]), "end": day_text(last_gap["gap_end"]),
        "missing_days": int(last_gap["missing_days"]),
        "days_before_latest": int((t0 - last_gap["gap_end"]).days)}
    steps = abrupt_steps(series)
    start = t0 - pd.Timedelta(days=t["recent_days"])
    review["abrupt_steps_last_90_days"] = [
        {"day": day_text(s.day), "change_m": rounded(s.change_m, 3),
         "persists": None if pd.isna(s.persists) else bool(s.persists)}
        for s in steps.itertuples() if s.day >= start]
    review["neighbours_context_only"] = neighbours
    review["station_flags"] = list(station.get("screening_flags", []))

    concerns = []
    counts = {k: sum(r["quality_flag"] == OK for r in v)
              for k, v in review["endpoint_readings"].items()}
    for name, count in counts.items():
        if count < t["sparse_endpoint_readings"]:
            concerns.append(f"{name} level rests on {count} reading")
    step = window["largest_daily_step"]
    if step and step["share_of_change"] >= t["dominant_step_share"]:
        concerns.append(f"one daily step ({step['change_m']:.2f} m, to {step['to_day']}) is "
                        f"{100 * step['share_of_change']:.0f}% of the change")
    reading = window["largest_reading_step"]
    if (reading and reading["share_of_change"] >= t["dominant_step_share"]
            and reading["change_m"] >= t["step_min_m"]):
        concerns.append(f"one reading-to-reading jump of {reading['change_m']:.2f} m "
                        f"({reading['to']})")
    spread = window["median_within_day_range_m"]
    if spread is not None and spread >= t["noise_ratio"] * change:
        concerns.append("typical within-day range is as large as the change")
    if window["missing_days_in_window"]:
        concerns.append(f"{window['missing_days_in_window']} missing day(s) inside the window")
    gap = review["last_gap_before_latest_day"]
    if (gap and gap["missing_days"] >= 2
            and gap["days_before_latest"] <= t["recent_gap_before_t0_days"]):
        concerns.append(f"gap of {gap['missing_days']} days ending {gap['end']}")
    if window["flagged_readings"]:
        concerns.append(f"{window['flagged_readings']} flagged reading(s) inside the window")
    # Only the day before speaks to the latest level; older end days show how recent the
    # change is, which is not a data-quality concern.
    previous = review["sensitivity"]["earlier_end_days"][0]
    if previous["state"] != "unusual":
        detail = (f" (change {previous['change_m']:.2f} m)"
                  if previous.get("change_m") is not None else "")
        concerns.append("depends on the latest day: ending the day before, the rule gives "
                        f"'{previous['state']}'{detail}")
    other = [b for b in review["sensitivity"]["other_baseline_days"]
             if b["state"] not in ("unusual", "no daily level")]
    if other:
        concerns.append(f"not unusual with {len(other)} of 4 other baseline days")
    review["not_unusual_on_earlier_end_days"] = [
        e["t0"] for e in review["sensitivity"]["earlier_end_days"] if e["state"] != "unusual"]
    shifts = [s for s in review["abrupt_steps_last_90_days"] if s["persists"]]
    if shifts:
        concerns.append(f"{len(shifts)} persistent abrupt level shift(s) in the last 90 days")
    elif review["abrupt_steps_last_90_days"]:
        concerns.append(f"{len(review['abrupt_steps_last_90_days'])} abrupt daily step(s) in "
                        "the last 90 days")
    for flag, text in (("stuck_run_recent", "repeated identical readings (7 days or more) in "
                                            "the last 90 days"),
                       ("dense_depth_band", "a dense 0.1 m depth band in its history"),
                       ("shared_coordinates", "source coordinates shared with another series"),
                       ("related_series", "another series is near-identical or very highly "
                                          "correlated"),
                       ("high_flag_share", "5% or more of readings flagged")):
        if flag in review["station_flags"]:
            concerns.append(text)

    reference = review["reference"]
    limits = []
    if reference["years"] < t["weak_reference_years"]:
        limits.append(f"only {reference['years']} prior years")
    if reference["n"] < t["weak_reference_n"]:
        limits.append(f"only {reference['n']} reference values")
    limits.append(f"{reference['n']} overlapping values give about "
                  f"{reference['non_overlapping_windows']} non-overlapping windows")
    for flag, text in (("large_between_year_difference",
                        "the same month differs by 10 m or more between years"),
                       ("opposed_seasonal_shape",
                        "at least one pair of years has opposed monthly shapes")):
        if flag in review["station_flags"]:
            limits.append(text)
    review["reference_limitations"] = limits
    review["concerns"] = concerns
    review["classification"] = (f"concerns found: {'; '.join(concerns)}" if concerns
                                else NO_CONCERN)
    return review
