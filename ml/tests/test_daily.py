"""T-DATA: daily median, gaps, coverage, staleness, no-valid-reading station."""

import pandas as pd
import pytest

from hydropulse_ml import daily as d
from hydropulse_ml.validation import JUMP, OK


def readings(entries):
    """(station, timestamp, depth[, flag]) tuples."""
    return pd.DataFrame({
        "station_id": [e[0] for e in entries],
        "measured_at": pd.to_datetime([e[1] for e in entries]),
        "depth_m": [float(e[2]) for e in entries],
        "quality_flag": [e[3] if len(e) > 3 else OK for e in entries],
    })


def test_daily_median_uses_only_ok_readings():
    data = readings([("a", "2026-01-01 00:00", 10), ("a", "2026-01-01 06:00", 12),
                     ("a", "2026-01-01 12:00", 17), ("a", "2026-01-01 18:00", 90, JUMP),
                     ("a", "2026-01-02 00:00", 11), ("a", "2026-01-02 06:00", 12)])
    result = d.daily_levels(data, "2026-01-02")
    assert result["median_depth_m"].tolist() == [12, 11.5]
    assert result["n_readings"].tolist() == [3, 2]
    assert result["n_flagged"].tolist() == [1, 0]


def test_day_boundary_is_the_calendar_day():
    data = readings([("a", "2026-01-01 23:59", 1), ("a", "2026-01-02 00:00", 3)])
    assert d.daily_levels(data, "2026-01-02")["median_depth_m"].tolist() == [1, 3]


def test_days_without_ok_readings_are_absent_not_filled():
    data = readings([("a", "2026-01-01", 1), ("a", "2026-01-02", 99, JUMP),
                     ("a", "2026-01-04", 3)])
    result = d.daily_levels(data, "2026-01-04")
    assert result["day"].dt.day.tolist() == [1, 4]


def test_as_of_excludes_later_data():
    data = readings([("a", "2026-01-01 12:00", 1), ("a", "2026-01-02 00:00", 2)])
    assert len(d.daily_levels(data, "2026-01-01")) == 1
    full = d.daily_levels(data, "2026-01-02")
    assert len(d.monthly_coverage(full, "2026-01-01")) == 1
    assert d.monthly_coverage(full, "2026-01-01")["valid_days"].tolist() == [1]
    stats = d.station_statistics(data, full, ["a"], "2026-01-01")
    assert stats["last_measured_at"].iloc[0] == pd.Timestamp("2026-01-01 12:00")


def test_gaps_are_per_station():
    data = readings([("a", "2026-01-01", 1), ("a", "2026-01-02", 1), ("a", "2026-01-05", 1),
                     ("a", "2026-01-12", 1), ("b", "2026-03-01", 1)])
    found = d.gaps(d.daily_levels(data, "2026-03-31"))
    assert found["missing_days"].tolist() == [2, 6]
    assert found["gap_start"].dt.day.tolist() == [3, 6]
    assert found["gap_end"].dt.day.tolist() == [4, 11]


def test_station_statistics_including_station_without_valid_reading():
    data = readings([("a", "2026-01-01 06:00", 1), ("a", "2026-01-05 18:00", 1),
                     ("b", "2026-01-05 00:00", -1, JUMP)])
    daily = d.daily_levels(data, "2026-01-13")
    result = d.station_statistics(data, daily, ["a", "b", "c"], "2026-01-13").set_index(
        "station_id")
    a, b, c = result.loc["a"], result.loc["b"], result.loc["c"]
    assert (a.valid_days, a.span_days, a.longest_gap_days, a.days_since_last) == (2, 5, 3, 8)
    assert a.span_coverage == pytest.approx(0.4) and bool(a.is_stale)
    assert (b.readings, b.ok_readings, b.valid_days) == (1, 0, 0)
    assert pd.isna(b.first_measured_at) and pd.isna(b.last_measured_at)
    assert pd.isna(b.longest_gap_days) and bool(b.is_stale)
    assert (c.readings, c.valid_days) == (0, 0) and bool(c.is_stale)


@pytest.mark.parametrize("as_of,stale", [("2026-01-08", False), ("2026-01-09", True)])
def test_stale_only_after_more_than_seven_days(as_of, stale):
    data = readings([("a", "2026-01-01", 1)])
    result = d.station_statistics(data, d.daily_levels(data, as_of), ["a"], as_of)
    assert bool(result["is_stale"].iloc[0]) is stale
    assert result["longest_gap_days"].iloc[0] == 0


def test_monthly_coverage_lists_empty_months_and_partial_final_month():
    data = readings([("a", "2026-01-31", 1), ("a", "2026-03-01", 1), ("a", "2026-03-02", 1),
                     ("b", "2026-03-10", 1)])
    result = d.monthly_coverage(d.daily_levels(data, "2026-03-10"), "2026-03-10")
    a = result[result["station_id"] == "a"]
    assert a["month"].tolist() == ["2026-01", "2026-02", "2026-03"]
    assert a["valid_days"].tolist() == [1, 0, 2]
    assert a["days_in_period"].tolist() == [31, 28, 10]
    assert result[result["station_id"] == "b"]["month"].tolist() == ["2026-03"]


def test_empty_input():
    empty = readings([])
    daily = d.daily_levels(empty, "2026-01-01")
    assert daily.empty and d.gaps(daily).empty
    assert d.monthly_coverage(daily, "2026-01-01").empty
