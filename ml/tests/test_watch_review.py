"""Watch review and verification status on synthetic readings only."""

import json

import pandas as pd
import pytest

from hydropulse_ml import daily, feasibility, quality_run, watch
from hydropulse_ml import watch_review as r

STATION = "st_a"
T0 = pd.Timestamp("2026-06-20")
AS_OF = "2026-06-20"
STATION_ROW = {"id": STATION, "display_name": "Synthetic", "district": "X",
               "coord_status": "plausible", "coord_note": None}


def make_readings(jump=0.0, decline=0.05, station=STATION):
    """Three seasons of 6-hourly readings; a late decline and one reading on the last day."""
    rows = []
    for year in (2024, 2025, 2026):
        for number, day in enumerate(pd.date_range(f"{year}-05-01", f"{year}-06-20")):
            depth = 10.0 + 0.001 * (number % 5) + (year - 2024) * 0.01
            if year == 2026 and day > T0 - pd.Timedelta(days=14):
                depth += decline * (day - (T0 - pd.Timedelta(days=14))).days
            hours = (0,) if day == T0 else (0, 6, 12, 18)
            for hour in hours:
                value = depth + 0.0001 * hour + (jump if day == T0 else 0.0)
                rows.append((station, day + pd.Timedelta(hours=hour), round(value, 4), "ok"))
    return pd.DataFrame(rows, columns=["station_id", "measured_at", "depth_m", "quality_flag"])


def make_warning(readings):
    series = feasibility.calendar_series(daily.daily_levels(readings, AS_OF))
    observed = watch.observed_trigger(series, T0)
    assert observed.trigger.state == watch.UNUSUAL
    return {"station_id": STATION, "status": "watch", "measurement_day": "2026-06-20",
            "baseline_day": observed.baseline_day.strftime("%Y-%m-%d"),
            "baseline_depth_m": round(observed.baseline_depth_m, 3),
            "latest_depth_m": round(float(series[T0]), 3),
            "observed_change_m": round(observed.trigger.change_m, 3),
            "observed_reference_n": observed.trigger.reference_n,
            "severity_band": observed.trigger.severity_band}


def reviewed(readings):
    return r.review_watch(make_warning(readings), readings, STATION_ROW, AS_OF)


def by_name(review):
    return {a["name"]: a for a in review["alternatives"]["results"]}


def results(review):
    return {c["id"]: c["result"] for c in review["criteria"]}


def test_chunked_reading_keeps_only_named_stations(tmp_path):
    frame = pd.concat([make_readings(), make_readings(station="st_b")])
    frame["measured_at"] = frame["measured_at"].dt.strftime("%Y-%m-%dT%H:%M:%S+05:30")
    path = tmp_path / "readings.csv"
    frame.to_csv(path, index=False)
    found = r.read_station_readings(path, [STATION], chunk_rows=37)
    assert set(found["station_id"]) == {STATION}
    assert len(found) == len(make_readings())
    assert found["measured_at"].is_monotonic_increasing


def test_steady_decline_survives_the_alternatives():
    review = reviewed(make_readings())
    named = by_name(review)
    assert named["as_issued_control"]["end_days_before_issued"] == 0
    assert named["days_with_at_least_2_ok_readings"]["end_days_before_issued"] == 1
    assert named["ends_one_day_earlier"]["state"] == watch.UNUSUAL
    found = results(review)
    assert found["DQ1"] == r.MET and found["DQ2"] == r.NOT_MET and found["DQ5"] == r.MET
    assert review["endpoint_ok_readings"] == {"baseline_day": 4, "latest_day": 1}


def test_single_reading_jump_is_exposed():
    review = reviewed(make_readings(jump=0.6, decline=0.004))
    assert by_name(review)["ends_one_day_earlier"]["state"] == watch.NORMAL
    found = results(review)
    assert found["DQ4"] == r.NOT_MET and found["DQ5"] == r.NOT_MET
    assert found["DQ9"] == r.NOT_MET
    step = review["abrupt"]["largest_window_reading_steps"][0]
    assert step["left_at_last_reading_of_that_day_m"] == step["change_m"]
    assert review["same_clock_changes_diagnostic"][0]["clock"] == "00:00"


def test_a_jump_that_relaxes_within_its_day_is_reported():
    readings = make_readings()
    spike = readings["measured_at"] == T0 - pd.Timedelta(days=4)
    readings.loc[spike, "depth_m"] += 0.4
    step = reviewed(readings)["abrupt"]["largest_window_reading_steps"][0]
    assert step["change_m"] > 0.4
    assert step["left_at_last_reading_of_that_day_m"] < 0.1


def test_gaps_flags_and_later_days_are_reported():
    readings = make_readings()
    inside = T0 - pd.Timedelta(days=5)
    readings = readings[readings["measured_at"].dt.normalize() != inside].copy()
    flagged = readings["measured_at"] == T0 - pd.Timedelta(days=3, hours=-6)
    readings.loc[flagged, "quality_flag"] = "suspect_jump"
    review = reviewed(readings)
    assert review["gaps"]["window_missing_days"] == 1
    assert review["gaps"]["last_gap"]["missing_days"] == 1
    assert review["flags"]["window"]["by_flag"] == {"suspect_jump": 1}
    assert review["after_measurement_day"] == {"readings": 0, "by_flag": {}}
    found = results(review)
    assert found["DQ7"] == r.NOT_MET and found["DQ6"] == r.NOT_AVAILABLE


def test_flagged_readings_after_the_measurement_day_are_counted():
    readings = make_readings()
    later = pd.DataFrame({"station_id": STATION, "measured_at": [T0 + pd.Timedelta(days=1)],
                          "depth_m": [-1.0], "quality_flag": ["suspect_at_or_above_ground"]})
    both = pd.concat([readings, later], ignore_index=True)
    review = r.review_watch(make_warning(readings), both, STATION_ROW, "2026-06-21")
    assert review["after_measurement_day"] == {
        "readings": 1, "by_flag": {"suspect_at_or_above_ground": 1}}
    assert review["later_complete_days"]["days"] == 0


def test_reference_sample_matches_the_rule_and_short_history_is_not_available():
    readings = make_readings()
    review = reviewed(readings)
    series = feasibility.calendar_series(daily.daily_levels(readings, AS_OF))
    values, years = watch.reference_changes(series, T0, T0, 14)
    sample = r.reference_values(series, T0, 14)
    assert [v for _, v, _ in sample] == values and years == 2
    left_out = review["reference"]["leave_one_year_out_diagnostic"]
    assert {x["state"] for x in left_out} == {watch.UNAVAILABLE}
    assert results(review)["DQ12"] == r.NOT_AVAILABLE
    assert results(review)["DQ11"] == r.NOT_MET


@pytest.mark.parametrize("coordinate", ["plausible", "unverified", "conflict", "confirmed"])
def test_status_is_always_needs_verification(coordinate):
    readings = make_readings()
    warning = make_warning(readings)
    review = r.review_watch(warning, readings, {**STATION_ROW, "coord_status": coordinate},
                            AS_OF)
    for criterion in review["criteria"]:  # even if every criterion were met
        criterion["result"] = r.MET
    entry = r.status_entry(review, warning)
    assert entry["verification_state"] == "needs_verification"
    assert entry["notification_eligible"] is False and entry["signoff"] is None
    assert entry["dimensions"]["local_conditions"] == "not_confirmed"
    expected = "confirmed" if coordinate == "confirmed" else f"{coordinate}_not_confirmed"
    assert entry["dimensions"]["coordinates"] == expected


def test_local_and_human_criteria_are_never_met_by_code():
    found = results(reviewed(make_readings()))
    assert found["LE1"] == found["LE2"] == r.NOT_AVAILABLE
    assert found["HS1"] == r.PENDING_HUMAN and found["CO1"] == r.NOT_MET


def test_fingerprint_changes_with_revised_readings():
    first = make_readings()
    warning = make_warning(first)
    revised = first.copy()
    revised.loc[revised["measured_at"] == T0, "depth_m"] += 0.0004

    def fingerprint(readings):
        return r.review_watch(warning, readings, STATION_ROW, AS_OF)["evidence_fingerprint"]

    assert fingerprint(first) == fingerprint(first.copy())
    assert fingerprint(first) != fingerprint(revised)


def test_a_watch_that_does_not_reproduce_stops_the_review():
    readings = make_readings()
    warning = {**make_warning(readings), "observed_change_m": 5.0}
    with pytest.raises(ValueError, match="does not reproduce"):
        r.review_watch(warning, readings, STATION_ROW, AS_OF)


def test_every_numeric_criterion_is_declared_a_proposal():
    for identifier, _, numeric, text in r.CRITERIA:
        assert numeric == ("{" in text), identifier
    assert r.CRITERIA_VERSION.startswith("watch-verification-proposal")


def publication(tmp_path):
    readings = make_readings()
    warning = make_warning(readings)
    folder = tmp_path / "pub"
    tables = folder / "tables"
    tables.mkdir(parents=True)
    levels = daily.daily_levels(readings, AS_OF)
    levels.assign(median_depth_m=levels["median_depth_m"].round(3)).to_csv(
        tables / "daily_levels.csv", index=False, date_format="%Y-%m-%d")
    readings.assign(measured_at=readings["measured_at"].dt.strftime(
        "%Y-%m-%dT%H:%M:%S+05:30")).to_csv(tables / "readings.csv", index=False)
    for name, value in (("stations.json", [STATION_ROW]), ("issued_warnings.json", [warning]),
                        ("station_aliases.json", []), ("source_snapshots.json", [])):
        (tables / name).write_text(json.dumps(value), encoding="utf-8")
    (folder / "manifest.json").write_text(
        json.dumps({"as_of": AS_OF, "publication_id": 1}), encoding="utf-8")
    (folder / "SHA256SUMS").write_text("".join(
        f"{quality_run.sha256(tables / n)}  tables/{n}\n" for n in quality_run.TABLES),
        encoding="utf-8")
    return folder


def test_run_is_deterministic_keyed_and_leaves_the_publication(tmp_path):
    folder = publication(tmp_path)

    def snapshot():
        return {p.name: p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    before = snapshot()
    outputs = []
    for name in ("one", "two"):
        r.run(folder, tmp_path / name)
        outputs.append({p.name: p.read_bytes() for p in sorted((tmp_path / name).iterdir())})
    assert outputs[0] == outputs[1] and snapshot() == before
    status = json.loads(outputs[0]["verification_status.json"])
    assert list(status["watches"]) == ["st_a|2026-06-20"]
    assert status["watches"]["st_a|2026-06-20"]["verification_state"] == "needs_verification"
    (folder / "tables" / "stations.json").write_text("[]", encoding="utf-8")
    with pytest.raises(quality_run.InputError):
        r.run(folder, tmp_path / "three")
    assert not (tmp_path / "three").exists()
