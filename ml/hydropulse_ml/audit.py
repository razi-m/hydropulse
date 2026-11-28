"""Station data audit (M1A-04). Evidence only: nothing here changes a reading."""

import math

import numpy as np
import pandas as pd

from . import daily, feasibility
from .validation import AT_OR_ABOVE_GROUND, CONFLICTING, DEPTH_RANGE, JUMP, OK

SYNOPTIC_HOURS = (0, 6, 12, 18)
FLOOR_BAND_M = 0.10
SEASON_HALF_WINDOW_DAYS = 15


def _round(value, digits=3):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return round(float(value), digits)


def _day(value):
    return None if value is None or pd.isna(value) else str(pd.Timestamp(value).date())


def resolve_station(stations: list[dict], district: str, name: str) -> str | None:
    """The single station with this district and display name, or ``None``."""
    found = [s["id"] for s in stations if s["district"] == district and s["display_name"] == name]
    if len(found) > 1:
        raise ValueError(f"{district}|{name} matches {len(found)} stations; use the station id")
    return found[0] if found else None


def distance_km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def identity_evidence(stations: list[dict], summary: list[dict], station_id: str) -> dict:
    """What the source data alone says about a station's identity and position."""
    station = next(s for s in stations if s["id"] == station_id)
    variants = next(s for s in summary if s["station_id"] == station_id)
    point = lambda s: tuple(s["source_key"].split("|")[-2:])  # noqa: E731
    lat, lon = float(station["source_latitude"]), float(station["source_longitude"])
    others = sorted(
        (round(distance_km(lat, lon, float(s["source_latitude"]),
                           float(s["source_longitude"])), 3), s["id"], s["district"],
         s["display_name"])
        for s in stations if s["id"] != station_id)
    return {
        "station": station,
        "rows_by_file": variants["rows_by_file"],
        "raw_variants": variants["raw_variants"],
        "stations_sharing_coordinates": [s["id"] for s in stations if s["id"] != station_id
                                         and point(s) == point(station)],
        "stations_with_same_name": [s["id"] for s in stations if s["id"] != station_id
                                    and s["display_name"].lower() == station["display_name"].lower()],
        "nearest_stations": [dict(zip(("distance_km", "id", "district", "display_name"), o))
                             for o in others[:5]],
        "independent_coordinate_confirmation": None,
        "note": "No independent station list or district boundary is available offline, "
                "so the position is not confirmed and coord_status stays 'unverified'.",
    }


def _longest_run(mask: pd.Series) -> tuple[int, str | None, str | None]:
    if not mask.any():
        return 0, None, None
    groups = (~mask).cumsum()[mask]
    sizes = groups.value_counts()
    best = sizes[sizes == sizes.max()].index.min()
    days = groups.index[groups == best]
    return int(sizes.max()), _day(days.min()), _day(days.max())


def depth_report(station_daily: pd.DataFrame, as_of) -> dict:
    """How the latest depth sits in the station's own history, and flat or floor behaviour."""
    series = feasibility.calendar_series(station_daily)
    if series.empty:
        return {}
    values = series.dropna()
    latest_day, latest = values.index[-1], values.iloc[-1]
    as_of = pd.Timestamp(as_of)
    offset = np.abs(values.index.day_of_year - as_of.day_of_year)
    season = values[(np.minimum(offset, 365 - offset) <= SEASON_HALF_WINDOW_DAYS)]

    # Most populated narrow depth band: a repeated limit shows up as a spike.
    ordered = np.sort(values.to_numpy())
    upper = np.searchsorted(ordered, ordered + FLOOR_BAND_M, side="right")
    start = int(np.argmax(upper - np.arange(len(ordered))))
    low = float(ordered[start])
    high = low + FLOOR_BAND_M
    in_band = (series >= low) & (series <= high + 1e-9)
    run, run_start, run_end = _longest_run(in_band)

    steps = series.diff()
    flat = steps.abs().round(6) <= 0.01
    flat_run, flat_start, flat_end = _longest_run(flat)
    largest = steps.abs().dropna().sort_values(ascending=False).head(10)
    per_year = {}
    for year, group in values.groupby(values.index.year):
        per_year[str(year)] = {
            "valid_days": len(group), "min": _round(group.min()),
            "median": _round(group.median()), "max": _round(group.max()),
            "days_in_band": int(((group >= low) & (group <= high + 1e-9)).sum()),
        }
    change = (series.shift(-feasibility.HORIZON_DAYS) - series).dropna()
    near_zero = {str(y): {"changes": len(g), "share_below_0_05_m": _round((g.abs() < 0.05).mean(), 4)}
                 for y, g in change.groupby(change.index.year)}
    return {
        "fourteen_day_changes_near_zero_by_start_year": near_zero,
        "latest_day": _day(latest_day),
        "latest_depth_m": _round(latest),
        "min_m": _round(values.min()), "median_m": _round(values.median()),
        "max_m": _round(values.max()),
        "latest_percentile_all_days": _round(100 * ((values < latest).mean()
                                                    + 0.5 * (values == latest).mean()), 1),
        "same_season": {
            "half_window_days": SEASON_HALF_WINDOW_DAYS,
            "by_year": {str(y): {"valid_days": len(g), "min": _round(g.min()),
                                 "median": _round(g.median()), "max": _round(g.max())}
                        for y, g in season.groupby(season.index.year)},
        },
        "per_year": per_year,
        "densest_band": {
            "low_m": _round(low), "high_m": _round(high),
            "days": int(in_band.sum()), "share_of_valid_days": _round(in_band.sum() / len(values), 4),
            "share_of_days_shallower": _round((values < low).mean(), 4),
            "longest_consecutive_days": run, "longest_run": [run_start, run_end],
        },
        "unchanged_days": {
            "definition": "daily median within 0.01 m of the previous day",
            "share": _round(flat.sum() / steps.notna().sum(), 4) if steps.notna().any() else None,
            "longest_run_days": flat_run, "longest_run": [flat_start, flat_end],
        },
        "largest_daily_steps": [{"day": _day(d), "change_m": _round(steps[d])}
                                for d in largest.index],
    }


def alignment_report(readings: pd.DataFrame) -> dict:
    """Share of readings on the six-hourly marks. This cannot prove the time zone."""
    times = readings["measured_at"]
    on_mark = times.dt.hour.isin(SYNOPTIC_HOURS) & (times.dt.minute == 0)
    return {
        "readings": len(times),
        "on_00_06_12_18": int(on_mark.sum()),
        "share_on_mark": _round(on_mark.mean(), 4) if len(times) else None,
        "share_on_mark_by_year": {str(y): _round(g.mean(), 4)
                                  for y, g in on_mark.groupby(times.dt.year)},
        "other_times_top": {k: int(v) for k, v in
                            times[~on_mark].dt.strftime("%H:%M").value_counts().head(8).items()},
        "interpretation": "Readings cluster on the six-hourly marks of the recorded clock. "
                          "The files state no time zone; IST remains an assumption.",
    }


def network_alignment(readings: pd.DataFrame) -> dict:
    """Per year, which six-hourly clock the whole network's readings fall on."""
    times = readings["measured_at"]
    exact = times.dt.minute == 0
    groups = np.select(
        [exact & times.dt.hour.isin(SYNOPTIC_HOURS), exact & times.dt.hour.isin((3, 9, 15, 21))],
        ["00_06_12_18", "03_09_15_21"], default="other")
    table = pd.crosstab(times.dt.year, groups, normalize="index")
    return {str(year): {k: _round(v, 4) for k, v in row.items()} for year, row in table.iterrows()}


def threshold_report(flagged: pd.DataFrame, jump_thresholds=(2.0, 3.0, 5.0, 10.0),
                     depth_thresholds=(50.0, 100.0, 150.0, 200.0)) -> dict:
    """Network-wide evidence for the suspect thresholds."""
    depth = flagged["depth_m"]
    reference = flagged["trailing_median_m"]
    eligible = flagged["quality_flag"].isin([OK, JUMP]) & reference.notna()
    deviation = (depth - reference).abs()[eligible]
    jumps = {str(t): int((deviation.round(6) > t).sum()) for t in jump_thresholds}

    positive = flagged[(flagged["quality_flag"] == AT_OR_ABOVE_GROUND)]
    source_value = (0.0 - positive["depth_m"]).round(3) + 0.0
    comparable = positive["trailing_median_m"].notna()
    mirrored = ((source_value[comparable]
                 - positive.loc[comparable, "trailing_median_m"]).abs() <= 1.0)

    total = flagged.groupby("station_id").size()
    depth_rows = {}
    for limit in depth_thresholds:
        above = flagged[(depth > limit) & (flagged["quality_flag"] != CONFLICTING)]
        per_station = above.groupby("station_id").size()
        depth_rows[str(limit)] = {
            "readings": len(above), "stations": len(per_station),
            "stations_mostly_above": int((per_station / total[per_station.index] > 0.5).sum()),
        }
    conflicts = flagged[flagged["quality_flag"] == CONFLICTING].groupby("station_id").size()
    warm = source_value.between(25.0, 35.0)
    clusters = {}
    for name, mask in (("exactly_1", source_value == 1.0), ("between_25_and_35", warm),
                       ("other", ~((source_value == 1.0) | warm))):
        group = positive[mask]
        clusters[name] = {
            "readings": len(group), "stations": int(group["station_id"].nunique()),
            "by_year": {str(k): int(v) for k, v in
                        group["measured_at"].dt.year.value_counts().sort_index().items()},
        }
    return {
        "time_alignment_by_year": network_alignment(flagged),
        "jump": {
            "eligible_readings_with_reference": int(eligible.sum()),
            "deviation_quantiles_m": {str(q): _round(deviation.quantile(q), 4)
                                      for q in (0.5, 0.9, 0.99, 0.999, 0.9999)},
            "readings_over_threshold_m": jumps,
        },
        "depth_range": depth_rows,
        "at_or_above_ground": {
            "readings": len(positive),
            "stations": int(positive["station_id"].nunique()),
            "exactly_zero": int((source_value == 0).sum()),
            "most_common_source_values": {f"{k:.3f}": int(v) for k, v in
                                          source_value.value_counts().head(10).items()},
            "share_in_ten_most_common_values": _round(
                source_value.value_counts().head(10).sum() / max(len(source_value), 1), 4),
            "with_trailing_reference": int(comparable.sum()),
            "within_1m_of_reference_if_sign_flipped": int(mirrored.sum()),
            "clusters_by_source_value": clusters,
        },
        "conflicting_duplicates": {
            "readings": int(conflicts.sum()), "stations": len(conflicts),
            "by_station": {k: int(v) for k, v in
                           conflicts.sort_values(ascending=False).head(10).items()},
        },
        "depth_range_flag_count": int((flagged["quality_flag"] == DEPTH_RANGE).sum()),
    }


def station_audit(station_id: str, flagged: pd.DataFrame, levels: pd.DataFrame,
                  stations: list[dict], summary: list[dict], as_of):
    """All evidence for one station. Returns ``(report, tables)``."""
    readings = daily.up_to(flagged[flagged["station_id"] == station_id], as_of)
    station_daily = levels[(levels["station_id"] == station_id) & (levels["day"] <= as_of)]
    statistics = daily.station_statistics(readings, station_daily, [station_id], as_of).iloc[0]
    gaps = daily.gaps(station_daily).sort_values(["missing_days", "gap_start"],
                                                 ascending=[False, True])
    coverage = daily.monthly_coverage(station_daily, as_of)
    series = feasibility.calendar_series(station_daily)
    distribution, window = feasibility.observed_window_report(series)
    as_of = pd.Timestamp(as_of)
    this_year = station_daily[station_daily["day"] >= pd.Timestamp(as_of.year, 1, 1)]
    depth = depth_report(station_daily, as_of)
    season_years = [int(y) for y in depth.get("same_season", {}).get("by_year", {})
                    if int(y) < as_of.year]
    report = {
        "station_id": station_id,
        "as_of": _day(as_of),
        "identity": identity_evidence(stations, summary, station_id),
        "coverage": {
            "first_measured_at": str(statistics["first_measured_at"]),
            "last_measured_at": str(statistics["last_measured_at"]),
            "readings": int(statistics["readings"]),
            "ok_readings": int(statistics["ok_readings"]),
            "valid_days": int(statistics["valid_days"]),
            "span_days": None if pd.isna(statistics["span_days"]) else int(statistics["span_days"]),
            "span_coverage": _round(statistics["span_coverage"], 4),
            "coverage_current_year": _round(len(this_year) / as_of.day_of_year, 4),
            "prior_same_season_years": season_years,
            "longest_gaps": [{"start": _day(g.gap_start), "end": _day(g.gap_end),
                              "missing_days": int(g.missing_days)}
                             for g in gaps.head(10).itertuples()],
            "full_months_below_50_percent": coverage.loc[coverage["coverage"] < 0.5,
                                                         "month"].tolist(),
        },
        "quality_flags": {k: int(v) for k, v in readings["quality_flag"].value_counts().items()},
        "depth": depth,
        "time_alignment": alignment_report(readings),
        "observed_window": window,
        "training_rows": feasibility.training_row_report(series),
    }
    tables = {
        "readings": readings,
        "flagged_readings": readings[readings["quality_flag"] != OK],
        "daily_series": station_daily,
        "monthly_coverage": coverage,
        "gaps": gaps,
        "observed_window_distribution": distribution,
    }
    return report, tables
