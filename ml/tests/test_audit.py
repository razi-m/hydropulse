"""M1A-04: feasibility counts and audit evidence on synthetic series."""

import json

import pandas as pd
import pytest

from hydropulse_ml import audit, feasibility as f
from hydropulse_ml.local_run import run
from synthetic import row, write_csv


def series(start, days, missing=(), value=10.0):
    index = pd.date_range(start, periods=days, freq="D")
    result = pd.Series(value, index=index)
    result.iloc[list(missing)] = float("nan")
    return result


def test_row_availability_counts_lags_and_target():
    table = f.row_availability(series("2026-01-01", 60))
    assert int((table["core"] & table["target"]).sum()) == 60 - 14 - 14
    assert int((table["with_long_lags"] & table["target"]).sum()) == 60 - 28 - 14


def test_one_missing_day_removes_every_row_that_needs_it():
    table = f.row_availability(series("2026-01-01", 60, missing=[30]))
    usable = table["core"] & table["target"]
    lost = {30 + lag for lag in f.CORE_LAGS} | {30 - 14}
    expected = [d for d in range(14, 46) if d not in lost]
    assert [(d - table.index[0]).days for d in table.index[usable]] == expected


def test_periods_purge_targets_that_cross_a_boundary():
    report = f.training_row_report(series("2022-10-01", 1500))
    core = report["core"]["periods"]
    # 2023-01-01 .. 2025-03-17: the last cutoff whose target is within the period
    assert core["development"]["daily_rows"] == (pd.Timestamp("2025-03-17")
                                                 - pd.Timestamp("2023-01-01")).days + 1
    assert core["calibration"]["daily_rows"] == (pd.Timestamp("2025-12-17")
                                                 - pd.Timestamp("2025-04-01")).days + 1


def test_training_rows_only_count_known_outcomes():
    report = f.training_row_report(series("2022-10-01", 400), thresholds=(1, 10_000))
    first = report["core"]["first_cutoff_with_training_rows"]
    # The first row is day 14; its outcome is known on day 28.
    assert first == {"1": str((pd.Timestamp("2022-10-01") + pd.Timedelta(days=28)).date()),
                     "10000": None}


def test_non_overlapping_selection():
    days = [pd.Timestamp("2026-01-01") + pd.Timedelta(days=d) for d in (0, 7, 14, 21, 35, 40)]
    assert [(d - days[0]).days for d in f.non_overlapping(days)] == [0, 14, 35]


def test_observed_window_needs_ten_of_fifteen_days_and_a_baseline():
    _, full = f.observed_window_report(series("2026-01-01", 30))
    assert full["cutoffs"] == 16 and full["share_passing_both"] == 1.0
    sparse_series = series("2026-01-01", 15, missing=range(1, 7))  # 9 valid days
    _, sparse = f.observed_window_report(sparse_series)
    assert sparse["share_complete"] == 0.0 and sparse["share_with_baseline"] == 1.0
    _, none = f.observed_window_report(series("2026-01-01", 15, missing=[0, 1, 2]))
    assert none["share_with_baseline"] == 0.0 and none["share_complete"] == 1.0


def test_depth_report_finds_a_repeated_floor():
    values = [74.54] * 20 + [75.0 + i * 0.3 for i in range(10)] + [74.55] * 5
    frame = pd.DataFrame({"day": pd.date_range("2025-10-01", periods=len(values)),
                          "median_depth_m": values})
    report = audit.depth_report(frame, "2025-11-04")
    band = report["densest_band"]
    assert band["low_m"] == 74.54 and band["days"] == 25
    assert band["longest_consecutive_days"] == 20 and band["share_of_days_shallower"] == 0


def test_distance():
    assert audit.distance_km(17.0, 78.0, 18.0, 78.0) == pytest.approx(111.19, abs=0.1)


TARGET = {"district": "HYDERABAD", "name": "Test Station", "role": "m1"}


def test_audit_run_writes_artifacts(tmp_path):
    rows = [row(i, time=f"{i:02d}-01-2026 06:00", value=f"-{10 + i / 10}") for i in range(1, 31)]
    rows.append(row(31, time="30-01-2026 12:00", value="1"))
    write_csv(tmp_path / "raw" / "a.csv", rows)
    artifacts = tmp_path / "artifacts"
    targets = [TARGET, {"district": "HYDERABAD", "name": "Absent", "role": "fallback"}]
    manifest = run(tmp_path / "raw", artifacts, artifacts_root=artifacts, targets=targets)
    found, missing = manifest["audited_stations"]
    assert missing["station_id"] is None
    folder = artifacts / "audit" / found["station_id"]
    report = json.loads((folder / "audit.json").read_text("utf-8"))
    assert report["quality_flags"] == {"ok": 30, "suspect_at_or_above_ground": 1}
    assert report["coverage"]["valid_days"] == 30
    assert report["time_alignment"]["share_on_mark"] == 1.0
    assert report["identity"]["independent_coordinate_confirmation"] is None
    assert (folder / "series.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    for name in ("daily_series.csv", "monthly_coverage.csv", "gaps.csv", "flagged_readings.csv",
                 "readings.csv", "observed_window_distribution.csv"):
        assert (folder / name).is_file()
    assert (artifacts / "audit" / "threshold_evidence.json").is_file()


def test_audit_outputs_are_reproducible(tmp_path):
    write_csv(tmp_path / "raw" / "a.csv",
              [row(i, time=f"{i:02d}-01-2026 06:00") for i in range(1, 21)])
    artifacts = tmp_path / "artifacts"
    for name in ("one", "two"):
        run(tmp_path / "raw", artifacts / name, artifacts_root=artifacts, targets=[TARGET])
    files = [p for p in (artifacts / "one").rglob("*.*") if p.name != "load_manifest.json"]
    assert len(files) > 15
    for path in files:
        twin = artifacts / "two" / path.relative_to(artifacts / "one")
        assert path.read_bytes() == twin.read_bytes(), path.name


def test_ambiguous_station_name_is_refused():
    stations = [{"id": "a", "district": "D", "display_name": "N"},
                {"id": "b", "district": "D", "display_name": "N"}]
    with pytest.raises(ValueError):
        audit.resolve_station(stations, "D", "N")


def test_station_notes_cover_the_approved_stations():
    from hydropulse_ml.local_run import station_notes

    notes = station_notes()
    assert "plateau" in notes["st_9635c3144c9d"]["quality_note"]
    assert notes["st_9635c3144c9d"]["pilot_excluded"] is False
    assert notes["st_7e3f920ee0df"]["pilot_excluded"] is True
