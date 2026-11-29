"""Offline snapshot export (CT-04 ``offline-1``) on a synthetic local publication."""

import copy
import json
from datetime import datetime

import pandas as pd
import pytest

from backend.pipeline import offline_export as offline, payload
from backend.pipeline.store import Store

ISSUED = datetime(2026, 11, 29, 9, 0, tzinfo=payload.IST)
GENERATED = "2026-11-29T10:00:00+05:30"
END = pd.Timestamp("2026-11-27")
MAPPED, HIDDEN, EMPTY, OUTSIDE = ("st_" + c * 12 for c in "abcd")
MD5 = "0123456789abcdef0123456789abcdef"
SECRET = r"D:\secret\raw\levels.csv"


def station(identifier, name, coord_status, last, pilot=True):
    return {"id": identifier, "source_key": f"X|{name}", "source_name": name,
            "display_name": name, "district": "HYDERABAD", "district_lgd_code": "1",
            "source_latitude": "17.400000", "source_longitude": "78.400000",
            "display_latitude": "17.400000", "display_longitude": "78.400000",
            "coord_status": coord_status,
            "coord_source": "cited source" if coord_status == "confirmed" else None,
            "coord_note": f"note on {name}", "is_pilot": pilot, "quality_note": None,
            "first_measured_at": last, "last_measured_at": last}


def tables(end=END, evaluation=True, status_note="first"):
    last = f"{end:%Y-%m-%d}T06:00:00+05:30"
    stations = [station(MAPPED, "Alpha", "confirmed", last),
                station(HIDDEN, "Beta", "conflict", last),
                station(EMPTY, "Gamma", "unverified", None),
                station(OUTSIDE, "Delta", "unverified", last, pilot=False)]
    series = pd.Series(10.0, index=pd.date_range("2023-01-01", end))
    warnings, outlooks = [], []
    for item in stations[:3]:
        empty = item["id"] == EMPTY
        outlook, warning = payload.station_issue(
            None if empty else series, None if empty else end + pd.Timedelta(hours=6), ISSUED,
            "No released operational model", None)
        outlooks.append({"station_id": item["id"], **outlook})
        warnings.append({"station_id": item["id"], **warning})
    levels = pd.DataFrame([
        {"station_id": s, "day": f"{d:%Y-%m-%d}", "median_depth_m": 10.25, "n_readings": 4,
         "n_flagged": 0}
        for s in (MAPPED, HIDDEN) for d in pd.date_range(end - pd.Timedelta(days=449), end)])
    version = "mv_" + "1" * 24
    scored = {name: None for name, _ in offline.EVALUATION}
    scored.update(station_id=MAPPED, model_version_id=version, outcome="failed",
                  outcome_reason="Did not beat persistence", mae_xgb_m=0.5,
                  evaluation_reused=False, label="retrospective (latest-revision data)")
    model = {name: None for name, _ in offline.MODEL}
    model.update(id=version, algorithm="xgboost", seed=42, params={"max_depth": 4},
                 created_at=ISSUED.isoformat(), artifact_path=SECRET, station_id=MAPPED)
    snapshot = {"resource_id": "res", "md5": MD5, "source_url": "https://example.org/a.csv",
                "size_bytes": 1, "source_last_modified": "2026-11-28T00:22:19.221413",
                "fetched_at": "2026-11-28T14:38:00+00:00", "local_path": SECRET,
                "latest_measured_at": last, "validation_status": "valid",
                "validation_note": None}
    return {
        "stations": stations,
        "areas": [{"id": "ar_" + s["id"][3:], "name": s["display_name"], "station_id": s["id"]}
                  for s in stations[:3]],
        "source_snapshots": [snapshot, {**snapshot, "resource_id": "training-only"}],
        "publication_snapshots": [{"resource_id": "res", "md5": MD5}],
        "model_versions": [model] if evaluation else [],
        "station_model_evaluations": [scored] if evaluation else [],
        "issued_outlooks": outlooks, "issued_warnings": warnings,
        "daily_levels": levels,
        "readings": pd.DataFrame([{"station_id": MAPPED, "measured_at": last, "depth_m": 10.0}]),
    }


def publish(store, fingerprint="f1", run_id=1, **options):
    return store.commit(tables(**options), {
        "processing_fingerprint": fingerprint, "run_id": run_id,
        "published_at": ISSUED.isoformat()})


@pytest.fixture
def store(tmp_path):
    made = Store(tmp_path / "publications")
    with made.lock():
        publish(made)
    made.write_refresh_status({"res": {
        "resource_id": "res", "resource_label": "Levels",
        "last_attempt_at": ISSUED.isoformat(), "last_attempt_status": "failed",
        "last_success_at": "2026-11-22T06:00:00+05:30", "last_source_change_at": None,
        "latest_downloaded_md5": MD5, "latest_validated_md5": MD5,
        "latest_published_md5": MD5, "latest_measured_at": "2026-11-27T06:00:00+05:30",
        "newer_version_published": True}})
    return made


def read(summary, name="snapshot.json"):
    with open(f"{summary['folder']}/{name}", "rb") as handle:
        return json.loads(handle.read())


def run(store, tmp_path, name="a", generated=GENERATED, **options):
    return offline.export(store, tmp_path / "out", generated, name, **options)


def test_shape_identity_and_types(store, tmp_path):
    summary = run(store, tmp_path)
    snapshot = read(summary)
    assert set(snapshot) == set(offline.TOP_LEVEL)
    assert snapshot["schema_version"] == "offline-1"
    assert snapshot["is_historical_example"] is True
    assert snapshot["publication"] == {
        "id": "1", "processing_fingerprint": "f1", "note": None,
        "published_at": "2026-11-29T09:00:00+05:30"}
    assert [r["station_id"] for r in snapshot["current_status"]] == [MAPPED, HIDDEN, EMPTY]
    assert {r["publication_id"] for r in snapshot["current_status"]} == {"1"}
    first = snapshot["current_status"][0]
    assert (first["id"], first["outlook_id"], first["district"]) == ("1", "1", "HYDERABAD")
    assert first["status"] and first["outlook_available"] is False
    card = snapshot["report_card"][0]
    assert (card["id"], card["publication_id"], card["seed"]) == ("1", "1", 42)
    assert card["model_created_at"] and card["mae_persistence_m"] is None
    assert [s["resource_id"] for s in snapshot["snapshots"]] == ["res"]
    assert snapshot["snapshots"][0]["source_last_modified"].endswith("+00:00")
    assert read(summary, "export_meta.json")["agreement"] == offline.AGREEMENT
    assert "agreement" not in snapshot


def test_computed_read_time_columns_are_left_to_the_consumer(store, tmp_path):
    row = read(run(store, tmp_path))["current_status"][0]
    assert not {"effective_status", "station_stale", "input_stale", "outlook_active",
                "outlook_expired", "has_newer_readings", "is_rolled_back"} & set(row)


def test_deterministic_bytes(store, tmp_path):
    first, second = run(store, tmp_path, "a"), run(store, tmp_path, "b")
    for name in ("snapshot.json", "export_meta.json", "SHA256SUMS"):
        assert (tmp_path / "out" / "a" / name).read_bytes() == (
            tmp_path / "out" / "b" / name).read_bytes()
    assert first["snapshot_sha256"] == second["snapshot_sha256"]
    assert run(store, tmp_path, "a")["snapshot_sha256"] == first["snapshot_sha256"]
    with pytest.raises(offline.ExportError, match="different export"):
        run(store, tmp_path, "a", "2026-11-30T10:00:00+05:30")
    run(store, tmp_path, "a", "2026-11-30T10:00:00+05:30", overwrite=True)


def test_generated_at_needs_a_zone(store, tmp_path):
    with pytest.raises(offline.ExportError, match="zone"):
        run(store, tmp_path, generated="2026-11-29T10:00:00")


def test_explicit_nulls_and_hidden_coordinates(store, tmp_path):
    rows = {r["station_id"]: r for r in read(run(store, tmp_path))["current_status"]}
    columns = {name for name, _ in offline.CURRENT_STATUS}
    assert all(set(r) == columns for r in rows.values())
    assert (rows[MAPPED]["display_latitude"], rows[MAPPED]["display_longitude"]) == (17.4, 78.4)
    assert rows[MAPPED]["coord_source"] == "cited source"
    for identifier in (HIDDEN, EMPTY):
        assert rows[identifier]["display_latitude"] is None
        assert rows[identifier]["display_longitude"] is None
        assert rows[identifier]["coord_note"]
    empty = rows[EMPTY]
    assert empty["measured_at"] is empty["target_day"] is empty["latest_depth_m"] is None
    assert empty["status"] == "insufficient_data" and empty["outlook_available"] is False
    assert empty["predicted_depth_m"] is None and empty["outlook_unavailable_reason"]


def test_no_private_fields_and_no_readings(store, tmp_path):
    summary = run(store, tmp_path)
    text = (tmp_path / "out" / "a" / "snapshot.json").read_text(encoding="utf-8")
    for word in ('"local_path"', '"artifact_path"', '"source_key"', '"source_url"', '"error"',
                 '"errors"', "secret", '"readings"', '"depth_m"', "newer_version_published",
                 OUTSIDE):
        assert word not in text
    assert "secret" not in json.dumps(read(summary, "export_meta.json"))


def test_history_range_is_400_days_to_each_station_s_newest_day(tmp_path):
    made = Store(tmp_path / "publications")
    payload_tables = tables()
    levels = payload_tables["daily_levels"]
    old = levels["station_id"] == HIDDEN  # stopped reporting long ago: keeps its own days
    levels.loc[old, "day"] = (pd.to_datetime(levels.loc[old, "day"])
                              - pd.Timedelta(days=700)).dt.strftime("%Y-%m-%d")
    with made.lock():
        made.commit(payload_tables, {"processing_fingerprint": "f1", "run_id": 1,
                                     "published_at": ISSUED.isoformat()})
    summary = run(made, tmp_path)
    rows = read(summary)["daily_levels"]
    assert [sum(r["station_id"] == s for r in rows) for s in (MAPPED, HIDDEN)] == [400, 400]
    assert summary["history"] == {"days_per_station": 400, "stations": 2,
                                  "earliest_day": "2023-11-24", "latest_day": "2026-11-27"}
    assert set(rows[0]) == {name for name, _ in offline.DAILY_LEVELS}


def test_freshness_metadata(store, tmp_path):
    snapshot = read(run(store, tmp_path))
    status = snapshot["refresh_status"][0]
    assert set(status) == {name for name, _ in offline.REFRESH_STATUS}
    assert status["last_attempt_status"] == "failed"
    assert status["last_success_at"] == "2026-11-22T06:00:00+05:30"
    assert status["last_source_change_at"] is None
    assert snapshot["current_status"][0]["last_measured_at"] == "2026-11-27T06:00:00+05:30"
    assert snapshot["generated_at"] == GENERATED


def test_rolled_back_publication(store, tmp_path):
    later = END + pd.Timedelta(days=1)
    with store.lock():
        publish(store, "f2", 2, end=later, evaluation=False)
        store.rollback(1, "bad input")
    summary = run(store, tmp_path)
    snapshot = read(summary)
    assert snapshot["publication"]["id"] == "1"
    assert snapshot["publication"]["note"] == "bad input"
    assert summary["is_rolled_back"] is True
    row = snapshot["current_status"][0]
    assert row["publication_note"] == "bad input"
    # One publication per file: nothing from the newer one.
    assert row["measurement_day"] == "2026-11-27"
    assert row["last_measured_at"] == "2026-11-27T06:00:00+05:30"
    assert summary["history"]["latest_day"] == "2026-11-27"
    assert len(snapshot["report_card"]) == 1


def test_publication_without_evaluations(tmp_path):
    made = Store(tmp_path / "publications")
    with made.lock():
        publish(made, evaluation=False)
    snapshot = read(run(made, tmp_path))
    assert snapshot["report_card"] == [] and snapshot["refresh_status"] == []


def test_nothing_published(tmp_path):
    with pytest.raises(offline.ExportError, match="nothing published"):
        run(Store(tmp_path / "publications"), tmp_path)


def test_tampered_publication_is_refused(store, tmp_path):
    path = store.folder(store.current()) / "tables" / "issued_warnings.json"
    path.write_text(path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(offline.ExportError, match="checksum"):
        run(store, tmp_path)
    assert not (tmp_path / "out" / "a").exists()


def test_checksum_sidecar(store, tmp_path):
    summary = run(store, tmp_path)
    folder = tmp_path / "out" / "a"
    assert offline.validate_folder(folder) == summary["row_counts"]
    path = folder / "snapshot.json"
    path.write_bytes(path.read_bytes().replace(b"10.25", b"10.26", 1))
    with pytest.raises(offline.SnapshotError, match="checksum mismatch"):
        offline.validate_folder(folder)
    (folder / "SHA256SUMS").unlink()
    with pytest.raises(offline.SnapshotError, match="unreadable"):
        offline.validate_folder(folder)


@pytest.mark.parametrize("version", ["offline-2", None, 1])
def test_unknown_version_is_rejected(store, tmp_path, version):
    snapshot = read(run(store, tmp_path))
    snapshot["schema_version"] = version
    with pytest.raises(offline.SnapshotError, match="unknown schema_version"):
        offline.validate(snapshot)


def break_rows(name, **values):
    return lambda s: s[name][1 if name == "current_status" else 0].update(values)


@pytest.mark.parametrize("change, message", [
    (break_rows("current_status", display_latitude=17.4, display_longitude=78.4), "unmappable"),
    (break_rows("current_status", publication_id="2"), "more than one publication"),
    (break_rows("current_status", publication_id=1), "bad value"),
    (break_rows("current_status", id="1"), "duplicate id"),
    (break_rows("current_status", effective_status="watch"), "keys differ"),
    (break_rows("current_status", predicted_depth_m=1.0), "holds values"),
    (break_rows("current_status", measured_at="2026-11-27T06:00:00"), "bad value"),
    (break_rows("current_status", local_path="x"), "private key"),
    (break_rows("current_status", status_reason=SECRET), "local path"),
    (break_rows("report_card", backtest_summary={"artifact_path": "x"}), "private key"),
    (break_rows("daily_levels", day="2020-01-01"), "history range"),
    (break_rows("daily_levels", median_depth_m=None), "bad value"),
    (lambda s: s["current_status"][0].pop("trigger"), "keys differ"),
    (lambda s: s["daily_levels"].append(copy.deepcopy(s["daily_levels"][0])), "duplicate"),
    (lambda s: s.update(is_historical_example=False), "must be true"),
    (lambda s: s.update(agreement="pending"), "top-level keys"),
])
def test_validator_rejects(store, tmp_path, change, message):
    snapshot = read(run(store, tmp_path))
    offline.validate(snapshot)
    change(snapshot)
    with pytest.raises(offline.SnapshotError, match=message):
        offline.validate(snapshot)


@pytest.mark.parametrize("name", ["..", "../x", "a/b", "frontend", ".hidden", ""])
def test_unsafe_output_names(store, tmp_path, name):
    if name == "":
        assert run(store, tmp_path, name)["folder"].endswith("publication-000001")
        return
    with pytest.raises(offline.ExportError):
        run(store, tmp_path, name)


def test_command_line_keeps_stores_under_artifacts(capsys):
    assert offline.main(["--store", "../../frontend"]) == 1
    assert "ml/artifacts" in capsys.readouterr().err
