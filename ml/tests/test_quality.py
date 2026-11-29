"""Station quality screening on synthetic series only."""

import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from hydropulse_ml import daily, feasibility, quality as q, quality_run, validation, watch
from hydropulse_ml.loader import LoadStats, iter_chunks
from synthetic import row, write_csv

STATION = "st_a"


def series(values, start="2026-01-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="D"),
                     dtype=float)


def readings(times, depths, flags=None):
    return pd.DataFrame({"station_id": STATION, "measured_at": pd.to_datetime(times),
                         "depth_m": np.asarray(depths, dtype=float),
                         "quality_flag": flags or ["ok"] * len(depths)})


def six_hourly(start, count):
    return pd.date_range(start, periods=count, freq="6h")


def test_coverage_staleness_and_gaps():
    values = series([1.0] * 100)
    values.iloc[10:50] = np.nan
    result = q.coverage_metrics(values, "2026-04-20")
    assert result["valid_days"] == 60
    assert result["longest_gap_days"] == 40
    assert result["longest_gap_start"] == "2026-01-11"
    assert result["longest_gap_end"] == "2026-02-19"
    assert result["gaps_over_30_days"] == 1
    assert result["days_since_last"] == 10 and result["is_stale"]
    assert result["missing_of_28"] == 10


def test_coverage_ignores_later_days_and_handles_no_data():
    result = q.coverage_metrics(series([1.0] * 30), "2026-01-10")
    assert result["valid_days"] == 10 and result["longest_gap_days"] == 0
    assert result["longest_gap_start"] is None
    empty = q.coverage_metrics(series([np.nan] * 3), "2026-01-03")
    assert empty["valid_days"] == 0 and empty["is_stale"]


def test_identical_runs_break_on_value_and_time_gap():
    times = list(six_hourly("2026-01-01", 40)) + list(six_hourly("2026-02-01", 4))
    depths = [5.0] * 36 + [5.1] * 8
    runs = q.identical_runs(readings(times, depths))
    assert list(runs["readings"]) == [36, 4, 4]
    result = q.repeat_metrics(readings(times, depths), "2026-02-02")
    assert result["stuck_runs"] == 1 and result["stuck_runs_recent"] == 1
    assert result["longest_identical_run_days"] == 8.75
    flagged = readings(times, depths, ["suspect_jump"] * 44)
    assert q.repeat_metrics(flagged, "2026-02-02")["stuck_runs"] == 0


def test_abrupt_step_below_the_reading_jump_rule_persists_or_not():
    found = q.abrupt_steps(series([10.0] * 20 + [13.0] * 20))
    assert len(found) == 1 and bool(found["persists"].iloc[0])
    found = q.abrupt_steps(series([10.0] * 20 + [13.0] + [10.0] * 20))
    assert len(found) == 2 and not any(p is True for p in found["persists"])


def test_a_typically_noisy_series_needs_a_larger_step():
    noisy = series([10.0 + (0.5 if i % 2 else 0.0) for i in range(40)])
    assert q.abrupt_steps(noisy).empty


def test_gap_level_shift():
    values = series([10.0] * 10 + [np.nan] * 20 + [18.0] * 10)
    result = q.step_metrics(values, "2026-02-09")
    assert result["gap_level_shifts"] == 1 and result["largest_gap_level_shift_m"] == 8.0
    assert result["abrupt_steps"] == 0


def test_precision_and_duplicates():
    precision = q.precision_metrics(["-1.5", "-2", "-2.500", "-3.125"])
    assert precision["share_integer"] == 0.25 and precision["share_le_1_decimal"] == 0.75
    assert precision["max_decimals"] == 3 and precision["smallest_distinct_step_m"] == 0.5
    parsed = pd.DataFrame({
        "measured_at": pd.to_datetime(["2026-01-01 00:00"] * 3 + ["2026-01-01 06:00"] * 2),
        "depth_m": [1.0, 1.005, 1.0, 2.0, 3.0]})
    assert q.duplicate_metrics(parsed) == {
        "duplicate_timestamps": 2, "duplicate_rows_removed": 3, "conflicting_timestamps": 1}


def test_sampling_and_flags():
    frame = readings(list(six_hourly("2026-01-01", 8)) + [pd.Timestamp("2026-01-03")],
                     [1, 2, 1, 2, 1, 2, 1, 2, -1],
                     ["ok"] * 8 + ["suspect_at_or_above_ground"])
    sampling = q.sampling_metrics(frame, "2026-01-03")
    assert sampling["share_on_00_06_12_18"] == 1.0
    assert sampling["latest_day_ok_readings"] == 4
    assert sampling["median_within_day_range_m"] == 1.0
    flags = q.flag_metrics(frame, "2026-01-03")
    assert flags["n_suspect_at_or_above_ground"] == 1 and flags["flag_share"] == 0.1111


def test_seasonal_metrics():
    index = pd.date_range("2024-01-01", "2025-12-31", freq="D")
    values = pd.Series(np.where(index.year == 2024, index.month, 30 - index.month),
                       index=index, dtype=float)
    result = q.seasonal_metrics(values)
    assert result["min_year_pair_correlation"] == -1.0
    assert result["max_same_month_between_year_range_m"] == 28.0


def test_metadata_aliases_ignore_telemetry_codes():
    def station(identifier, name, latitude):
        return {"id": identifier, "display_name": name,
                "source_key": f"D|{name}|{latitude}|78.0000"}

    stations = [station("a", "Alwal_1", "17.0000"), station("b", "Alwal_2", "17.1000"),
                station("c", "Other", "17.0000"), station("d", "TSGWD_1", "17.2000"),
                station("e", "TSGWD_2", "17.3000")]
    found = q.metadata_aliases(stations, ["a", "b", "d", "e"])
    assert found["a"] == {"shared_coordinates_with": ["c"], "similar_name_with": ["b"]}
    assert found["d"]["similar_name_with"] == []


def test_series_aliases():
    base = series(np.sin(np.arange(300) / 9) + 10)
    other = series(np.random.default_rng(1).normal(10, 1, 300))
    pairs = q.series_aliases(pd.DataFrame({"a": base, "b": base, "c": base + 2, "d": other}))
    kinds = {(p["station_a"], p["station_b"]): p["kinds"] for p in pairs}
    assert "near_identical_values" in kinds[("a", "b")]
    assert "constant_offset_copy" in kinds[("a", "c")]
    assert not any("d" in pair for pair in kinds)


def test_screening_flags():
    assert q.screening_flags({"valid_days": 0}) == ["no_valid_data"]
    assert q.screening_flags({"valid_days": 10, "is_stale": False}) == []
    flags = q.screening_flags({"valid_days": 10, "is_stale": False, "dense_band_share": 0.2,
                               "dense_band_share_shallower": 0.01,
                               "latest_day_ok_readings": 1})
    assert flags == ["dense_depth_band", "near_shallowest_band", "single_reading_latest_day"]


def watch_case(jump_on_last_day=False):
    """Two quiet prior years, then deeper water at the end of 2026."""
    index = pd.date_range("2024-01-01", "2026-11-27", freq="D")
    depth = pd.Series(10.0 + 0.001 * (np.arange(len(index)) % 7), index=index)
    if jump_on_last_day:
        depth.iloc[-1] = 11.0
    else:
        tail = depth.index > "2026-11-13"
        depth[tail] = 10.0 + 0.07 * np.arange(1, tail.sum() + 1)
    times = [d + pd.Timedelta(hours=h) for d in index for h in (0, 6, 12, 18)
             if d < index[-1] or h == 0]
    frame = readings(times, [depth[t.normalize()] for t in times])
    values = feasibility.calendar_series(daily.daily_levels(frame, index[-1]))
    observed = watch.observed_trigger(values, index[-1])
    warning = {
        "station_id": STATION, "measurement_day": "2026-11-27",
        "baseline_day": str(observed.baseline_day.date()),
        "observed_change_m": round(observed.trigger.change_m, 3),
        "observed_reference_n": observed.trigger.reference_n}
    return warning, frame, values


def test_watch_review_names_a_single_reading_driver_and_never_verifies():
    warning, frame, values = watch_case(jump_on_last_day=True)
    review = q.watch_review(warning, frame, values, {"screening_flags": []}, [])
    assert review["reproduced_from_publication"]
    assert review["classification"].startswith("concerns found")
    text = " ".join(review["concerns"])
    assert "rests on 1 reading" in text and "depends on the latest day" in text
    assert "daily step" in text
    assert "verified" not in review["classification"]
    assert review["reference"]["years"] == 2


def test_watch_review_gradual_change_and_station_flags():
    warning, frame, values = watch_case()
    review = q.watch_review(warning, frame, values, {"screening_flags": []}, [])
    assert review["concerns"] == ["latest_day level rests on 1 reading"]
    flagged = q.watch_review(warning, frame, values,
                             {"screening_flags": ["shared_coordinates"]}, [])
    assert any("shared" in c for c in flagged["concerns"])


def test_watch_review_without_a_concern_and_when_it_cannot_assess():
    warning, frame, values = watch_case()
    extra = readings([pd.Timestamp("2026-11-27 06:00")], [values.iloc[-1]])
    review = q.watch_review(warning, pd.concat([frame, extra], ignore_index=True), values,
                            {"screening_flags": []}, [])
    assert review["classification"] == q.NO_CONCERN
    wrong = {**warning, "observed_change_m": 5.0}
    assert q.watch_review(wrong, frame, values, {}, [])["classification"] == q.CANNOT_ASSESS


def publication(tmp_path):
    """A one-station publication and its original file, built by the real cleaning code."""
    rows = [row(i, time=t.strftime("%d-%m-%Y %H:%M"), value=f"-{5 + i % 3 * 0.01:.2f}")
            for i, t in enumerate(six_hourly("2026-01-01", 120))]
    path = write_csv(tmp_path / "raw" / "a.csv", rows + [rows[-1]])
    chunk = next(iter_chunks(path, LoadStats()))
    key, identifier = chunk.rows["source_key"].iloc[0], chunk.rows["station_id"].iloc[0]
    parsed, _ = validation.parse_rows(chunk.rows)
    flagged = validation.flag_readings(validation.collapse_duplicates(parsed)[0])
    folder = tmp_path / "artifacts" / "publication"
    tables = folder / "tables"
    tables.mkdir(parents=True)
    as_of = flagged["measured_at"].max().normalize()
    flagged.assign(measured_at=flagged["measured_at"].dt.strftime("%Y-%m-%dT%H:%M:%S+05:30")) \
        .to_csv(tables / "readings.csv", index=False)
    daily.daily_levels(flagged, as_of).to_csv(tables / "daily_levels.csv", index=False)
    station = {"id": identifier, "is_pilot": True, "display_name": "x", "district": "D",
               "coord_status": "unverified", "source_key": key,
               "source_latitude": "17.0", "source_longitude": "78.0"}
    contents = {"stations.json": [station], "issued_warnings.json": [],
                "station_aliases.json": [],
                "source_snapshots.json": [{"local_path": str(path),
                                           "md5": hashlib.md5(path.read_bytes()).hexdigest()}]}
    for name, value in contents.items():
        (tables / name).write_text(json.dumps(value), encoding="utf-8")
    (folder / "manifest.json").write_text(json.dumps({"as_of": str(as_of.date())}),
                                          encoding="utf-8")
    (folder / "SHA256SUMS").write_text("".join(
        f"{quality_run.sha256(tables / n)}  tables/{n}\n" for n in quality_run.TABLES),
        encoding="utf-8")
    return folder, path


def test_run_is_deterministic_checks_inputs_and_leaves_originals(tmp_path):
    folder, raw = publication(tmp_path)
    before = raw.read_bytes()
    root = tmp_path / "artifacts"
    outputs = []
    for name in ("one", "two"):
        summary = quality_run.run(folder, root / name, artifacts_root=root)
        outputs.append({p.name: p.read_bytes() for p in sorted((root / name).iterdir())})
    assert outputs[0] == outputs[1] and raw.read_bytes() == before
    assert summary["pilot_stations"] == 1
    assert summary["raw_to_publication_count_mismatches"] == []
    rows = json.loads(outputs[0]["station_quality.json"])
    assert rows[0]["duplicate_rows_removed"] == 1
    (folder / "tables" / "stations.json").write_text("[]", encoding="utf-8")
    with pytest.raises(quality_run.InputError):
        quality_run.run(folder, root / "three", artifacts_root=root)


def test_run_refuses_a_changed_original(tmp_path):
    folder, raw = publication(tmp_path)
    raw.write_bytes(raw.read_bytes() + b"\n")
    with pytest.raises(quality_run.InputError):
        quality_run.run(folder, tmp_path / "artifacts" / "out",
                        artifacts_root=tmp_path / "artifacts")
