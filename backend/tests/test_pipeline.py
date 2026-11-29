"""Local pipeline tests on synthetic files: publication, retries, recovery and rollback."""

import hashlib
import json
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from backend.pipeline import checks, config, evaluations, payload, readtime, run as pipeline
from backend.pipeline import rain_export, store as store_module
from backend.pipeline.store import LockHeld, Store, StoreError
import guards

ISSUED = datetime(2026, 11, 29, 9, 0, tzinfo=payload.IST)
DATASET = "synthetic-groundwater"
HEADER = ("Station,District,District LGD Code,Latitude,Longitude,Data Acquisition Time,"
          "Groundwater Level Telemetry 6 Hourly (meter)\n")
SETTINGS = {"version": "test", "dataset": DATASET,
            "pilot_districts": ["HYDERABAD", "MEDCHAL"],
            "gates": {"max_missing_station_share": 0.2, "max_hard_invalid_share": 0.1},
            "evaluation_report": "m1b/report.json", "no_model_reason": "No released operational model"}
END = pd.Timestamp("2026-11-27")


def station_lines(name, district, lat, lon, depth, end=END, start="2023-01-01"):
    lines = []
    for day in pd.date_range(start, end):
        lines.append(f"{name},{district},1,{lat},{lon},{day:%d-%m-%Y} 06:00,{-depth(day):.3f}\n")
    return lines


def seasonal(day):
    return 10 + np.sin(2 * np.pi * day.day_of_year / 365.25)


def falling(day):
    return seasonal(day) + max(0, (day - (END - pd.Timedelta(days=20))).days) * 0.15


def network(end=END, drop=()):
    parts = {
        "Falls": station_lines("Falls", "Hyderabad", 17.40, 78.40, falling, end),
        "Steady": station_lines("Steady", "Hyderabad", 17.45, 78.45, seasonal, end),
        "Old": station_lines("Old", "Medchal", 17.60, 78.50, seasonal, pd.Timestamp("2026-10-01")),
        "Broken": station_lines("Broken", "Medchal", 17.61, 78.51, lambda d: -1.0,
                                start="2026-11-01", end=end),
        "Elsewhere": station_lines("Elsewhere", "Warangal", 17.45, 78.45, seasonal, end),
    }
    return HEADER + "".join(line for name, lines in parts.items() if name not in drop
                            for line in lines)


class World:
    """Temporary raw folder, metadata, artifacts and store."""

    def __init__(self, root):
        self.root = root
        self.dirs = config.DataDirs(root / "raw", root / "data" / "snapshots",
                                    root / "data" / "rainfall", root / "data" / "manifests")
        self.dirs.raw.mkdir(parents=True)
        (self.dirs.manifests / "metadata").mkdir(parents=True)
        self.artifacts = root / "artifacts"
        self.store = Store(self.artifacts / "publications")
        self.versions = 0

    def source(self, text, name="levels.csv"):
        """Replace the held source file and publish matching portal metadata."""
        (self.dirs.raw / name).write_bytes(text.encode())
        self.metadata(hashlib.md5(text.encode()).hexdigest())

    def metadata(self, md5):
        self.versions += 1
        result = {"name": DATASET, "resources": [{
            "id": "res-groundwater", "name": "Levels", "format": "CSV", "hash": md5,
            "url": "https://nwdp.nwic.gov.in/levels.csv", "size": 1,
            "last_modified": "2026-11-28T00:00:00"}]}
        path = self.dirs.manifests / "metadata" / f"{DATASET}_{self.versions:04d}.json"
        path.write_text(json.dumps(result), encoding="utf-8")

    def run(self, at=ISSUED, **options):
        return pipeline.run(self.store, self.dirs, SETTINGS, issued=at,
                            artifacts_root=self.artifacts, notes={}, **options)

    def table(self, name):
        return self.store.read(self.store.current(), name)

    def by_name(self, table):
        names = {s["id"]: s["display_name"] for s in self.table("stations")}
        return {names[r["station_id"]]: r for r in self.table(table)}


@pytest.fixture
def world(tmp_path):
    made = World(tmp_path)
    made.source(network())
    return made


def test_measured_only_publication(world):
    code, record = world.run()
    assert (code, record["status"]) == (0, "succeeded")
    warnings, outlooks = world.by_name("issued_warnings"), world.by_name("issued_outlooks")
    assert set(warnings) == {"Falls", "Steady", "Old", "Broken"}  # pilot districts only
    assert warnings["Falls"]["status"] == "watch" and warnings["Falls"]["trigger"] == "observed"
    assert warnings["Falls"]["severity_band"] >= 1 and warnings["Falls"]["is_new_watch"]
    assert warnings["Steady"]["status"] == "no_unusual_decline"
    assert warnings["Steady"]["observed_evidence"] == 100
    assert warnings["Old"]["status"] == "insufficient_data"
    assert "No new readings since 2026-10-01" in warnings["Old"]["status_reason"]
    assert warnings["Broken"]["status"] == "insufficient_data"
    assert warnings["Broken"]["measured_at"] is None
    assert warnings["Broken"]["observed_evidence"] is None
    assert all(w["forecast_state"] == "unavailable" and w["forecast_evidence"] is None
               and w["l0_stress"] is None for w in warnings.values())
    assert all(not o["available"] and o["predicted_depth_m"] is None
               and o["unavailable_reason"] == "No released operational model"
               for o in outlooks.values())
    assert world.table("station_model_evaluations") == []
    stations = {s["display_name"]: s for s in world.table("stations")}
    assert stations["Steady"]["coord_status"] == "conflict"  # shared with a non-pilot series
    assert stations["Falls"]["coord_status"] == "unverified"
    assert set(world.table("readings")["station_id"]) <= {s["id"] for s in stations.values()}
    assert all(r["ok"] for r in world.store.verify())
    status = world.store.refresh_status()["res-groundwater"]
    assert status["latest_published_md5"] == status["latest_downloaded_md5"]
    assert status["latest_measured_at"] == "2026-11-27T06:00:00+05:30"


def test_unchanged_input_is_skipped_and_force_never_duplicates(world):
    world.run()
    code, record = world.run()
    assert (code, record["status"]) == (0, "skipped_unchanged")
    code, record = world.run(force=True)
    assert record["status"] == "succeeded" and "not published again" in record["note"]
    assert len(world.store.index()["publications"]) == 1


def test_dry_run_publishes_nothing(world):
    code, record = world.run(dry_run=True)
    assert code == 0 and record["row_counts"]["issued_warnings"] == 4
    assert world.store.current() is None and world.store.refresh_status() == {}


def test_new_version_publishes_again_and_keeps_history(world):
    world.run()
    first = world.store.folder(world.store.current())
    before = {p.name: p.read_bytes() for p in first.rglob("*") if p.is_file()}
    revised = network().replace(f"Steady,Hyderabad,1,17.45,78.45,27-11-2026 06:00,",
                                "Steady,Hyderabad,1,17.45,78.45,27-11-2026 12:00,")
    world.source(revised)
    code, record = world.run(at=ISSUED + timedelta(days=1))
    assert record["status"] == "succeeded" and world.store.current()["publication_id"] == 2
    assert world.by_name("issued_warnings")["Falls"]["is_new_watch"] is False
    assert before == {p.name: p.read_bytes() for p in first.rglob("*") if p.is_file()}


def test_failed_run_keeps_publication_and_can_be_retried(world):
    world.run()
    world.source("not,a,valid,file\n1,2,3,4\n")
    code, record = world.run()
    assert (code, record["status"]) == (1, "failed")
    assert str(world.root) not in record["error"]
    assert world.store.current()["publication_id"] == 1
    status = world.store.refresh_status()["res-groundwater"]
    assert status["last_attempt_status"] == "failed"
    assert status["latest_published_md5"] != status["latest_downloaded_md5"]
    world.source(network() + "\n")
    assert world.run()[1]["status"] == "succeeded"


def test_missing_source_version_fails_without_publishing(world):
    world.metadata("f" * 32)  # newer version published but not held
    code, record = world.run()
    assert record["status"] == "succeeded"
    assert world.store.refresh_status()["res-groundwater"]["newer_version_published"] is True
    (world.dirs.raw / "levels.csv").unlink()
    code, record = world.run()
    assert (code, record["status"]) == (1, "failed") and "collect it first" in record["error"]


@pytest.mark.parametrize("changed, gate", [
    (network(end=END - pd.Timedelta(days=3)), "latest_measurement_not_backwards"),
    (network(drop=("Steady",)), "missing_station_share"),
])
def test_quality_gates_keep_the_publication(world, changed, gate):
    world.run()
    world.source(changed)
    code, record = world.run()
    assert (code, record["status"]) == (2, "quality_gate_failed")
    assert record["gate_results"][gate]["passed"] is False
    assert world.store.current()["publication_id"] == 1
    assert world.run()[1]["status"] == "quality_gate_failed"  # retried, not skipped


def test_crash_after_commit_is_recovered_without_duplicate(world, monkeypatch):
    original = Store.record_run

    def crash_on_finish(self, record):
        if record["status"] == "succeeded":
            raise KeyboardInterrupt
        original(self, record)

    monkeypatch.setattr(Store, "record_run", crash_on_finish)
    with pytest.raises(KeyboardInterrupt):
        world.run()
    monkeypatch.setattr(Store, "record_run", original)
    code, record = world.run()
    assert record["recovered_runs"] == [1] and record["status"] == "skipped_unchanged"
    assert world.store.runs()[1]["note"] == "recovered after crash"
    assert len(world.store.index()["publications"]) == 1


def test_crash_before_commit_leaves_nothing_visible(world, monkeypatch):
    original = store_module._replace

    def crash_on_index(path, text):
        if path.name == "index.json":
            raise KeyboardInterrupt
        original(path, text)

    monkeypatch.setattr(store_module, "_replace", crash_on_index)
    with pytest.raises(KeyboardInterrupt):
        world.run()
    assert world.store.current() is None
    monkeypatch.setattr(store_module, "_replace", original)
    code, record = world.run()
    assert world.store.runs()[1]["status"] == "abandoned"
    assert record["status"] == "succeeded" and world.store.current()["publication_id"] == 1
    assert all(r["ok"] for r in world.store.verify())


def test_torn_run_log_line_is_tolerated(world):
    world.run()
    with open(world.store.root / "runs.jsonl", "a", encoding="utf-8") as handle:
        handle.write('{"run_id": 2, "stat')
    assert world.run()[1]["run_id"] == 2
    assert world.store.runs()[2]["status"] == "skipped_unchanged"


def test_second_run_cannot_start_while_one_holds_the_lock(world):
    with world.store.lock():
        with pytest.raises(LockHeld):
            world.run()
    assert world.run()[0] == 0


def test_rollback_switches_current_and_read_time_rules_apply(world):
    world.run()
    world.source(network(end=END + pd.Timedelta(days=10)))
    later = ISSUED + timedelta(days=10)
    world.run(at=later)
    with pytest.raises(StoreError):
        world.store.rollback(1, " ")
    with pytest.raises(StoreError):
        world.store.rollback(2, "already current")
    world.store.rollback(1, "bad input")
    rows = {r["display_name"]: r for r in readtime.current_status(world.store, later)}
    assert rows["Falls"]["is_rolled_back"] and rows["Falls"]["input_stale"]
    assert rows["Falls"]["effective_status"] == "insufficient_data"
    assert rows["Falls"]["has_newer_readings"] and not rows["Falls"]["station_stale"]
    assert rows["Falls"]["effective_reason"].startswith("Latest warning was based on readings")
    assert rows["Falls"]["warning"]["status"] == "watch"  # issued record unchanged
    assert len(world.store.index()["publications"]) == 2


def test_tampered_publication_is_detected_and_not_restored(world):
    world.run()
    world.source(network() + "\n")
    world.run()
    path = world.store.folder(world.store.entry(1)) / "tables" / "issued_warnings.json"
    path.write_text(path.read_text(encoding="utf-8").replace("watch", "other"), encoding="utf-8")
    assert world.store.verify()[0]["ok"] is False
    with pytest.raises(StoreError):
        world.store.rollback(1, "try")


def test_read_view_orders_watch_first_and_hides_unmappable_coordinates(world):
    world.run()
    rows = readtime.current_status(world.store, ISSUED)
    assert [r["effective_status"] for r in rows] == [
        "watch", "insufficient_data", "insufficient_data", "no_unusual_decline"]
    assert all(r["display_latitude"] is None for r in rows)
    later = readtime.current_status(world.store, ISSUED + timedelta(days=8))
    assert {r["effective_status"] for r in later} == {"insufficient_data"}


@pytest.mark.parametrize("age, stale", [(7, False), (8, True)])
def test_staleness_boundary(age, stale):
    warning = {"measured_at": "2026-11-20T06:00:00+05:30", "status": "no_unusual_decline"}
    outlook = {"available": False, "target_day": "2026-12-04"}
    now = datetime(2026, 11, 20, 23, 0, tzinfo=payload.IST) + timedelta(days=age)
    result = readtime.effective(warning, outlook, warning["measured_at"], now)
    assert result["input_stale"] is stale
    assert result["outlook_active"] is False and result["outlook_expired"] is False


def test_outlook_expiry_after_target_day():
    warning = {"measured_at": "2026-12-10T06:00:00+05:30", "status": "watch"}
    outlook = {"available": True, "target_day": "2026-12-09"}
    result = readtime.effective(warning, outlook, warning["measured_at"],
                                datetime(2026, 12, 11, tzinfo=payload.IST))
    assert result["outlook_expired"] and not result["outlook_active"]


VECTORS = json.loads((pipeline.SETTINGS.parent / "readtime_vectors.v1.json")
                     .read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", VECTORS, ids=[c["name"] for c in VECTORS])
def test_shared_read_time_vectors(case):
    result = readtime.effective(
        case["issued_warning"], case["issued_outlook"], case["station_last_measured_at"],
        datetime.fromisoformat(case["now"]), case["is_rolled_back"])
    assert {k: result[k] for k in case["expected"]} == case["expected"]


def test_approved_coordinates_apply_only_to_the_exact_unshared_position(world):
    world.run()
    stations = {s["display_name"]: s for s in world.table("stations")}
    def decision(name, latitude, longitude):
        return {stations[name]["id"]: {"source_latitude": latitude, "source_longitude": longitude,
                                       "station_code": "CODE1"}}
    decided = {**decision("Falls", "17.4000", "78.4000"),
               **decision("Steady", "17.4500", "78.4500"),   # shared: stays a conflict
               **decision("Old", "17.0000", "78.0000")}      # position changed: ignored
    code, record = world.run(coordinates=decided)
    assert record["status"] == "succeeded" and len(world.store.index()["publications"]) == 2
    after = {s["display_name"]: s for s in world.table("stations")}
    assert after["Falls"]["coord_status"] == "plausible" and "CODE1" in after["Falls"]["coord_source"]
    assert "not confirmed" in after["Falls"]["coord_note"]
    assert after["Steady"]["coord_status"] == "conflict"
    assert after["Old"]["coord_status"] == "unverified"
    rows = {r["display_name"]: r for r in readtime.current_status(world.store, ISSUED)}
    assert rows["Falls"]["display_latitude"] is not None
    assert rows["Steady"]["display_latitude"] is None and rows["Old"]["display_latitude"] is None


def report(outcome="failed"):
    version = {k: None for k in evaluations.VERSION_KEYS}
    version.update(id="mv_x", source_md5s=["a" * 32])
    return {
        "station_id": "st_000000000001", "label": "retrospective (latest-revision data)",
        "model_version": version, "interval": {"n_calibration_errors": 28},
        "gate": {"outcome": outcome, "reason": "Did not beat persistence", "ratio": 0.9504,
                 "skill": 0.0496, "ratio_interval": [0.8, 1.2],
                 "metrics": {"scored_cutoffs": 44, "non_overlapping_windows": 22,
                             "mae_xgb_m": 0.4, "mae_persistence_m": 0.42}},
        "warning_evaluation": {
            "outcomes": {k: 0 for k in evaluations.OUTCOME_KEYS}, "events_without_forecast": 1,
            "events": [{"lead_days": None}], "precision": None, "recall": None}}


def test_failed_evaluation_publishes_no_quantiles_or_interval(tmp_path):
    path = tmp_path / "m1b" / "report.json"
    path.parent.mkdir()
    path.write_text(json.dumps(report()), encoding="utf-8")
    result = evaluations.load(path)["evaluation"]
    assert result["outcome"] == "failed" and result["error_quantiles"] is None
    assert result["interval_lo_m"] is None and result["exceedance_reliability"] is None
    assert result["mae_ratio"] == 0.95 and result["warning_eval"]["lead_days"] == [None]
    path.write_text(json.dumps(report("passed")), encoding="utf-8")
    with pytest.raises(evaluations.EvaluationError):
        evaluations.load(path)
    assert evaluations.load(tmp_path / "absent.json") is None


def test_payload_checks_reject_forecast_values_without_availability(world):
    world.run()
    tables = {name: world.table(name) for name in (
        "stations", "areas", "source_snapshots", "run_snapshots", "publication_snapshots",
        "publications", "model_versions", "model_version_snapshots", "publication_models",
        "station_model_evaluations", "issued_outlooks", "issued_warnings", "readings",
        "daily_levels")}
    checks.check(tables)
    tables["issued_outlooks"][0]["predicted_depth_m"] = 11.0
    tables["issued_warnings"][0]["status"] = "watch"
    tables["issued_warnings"][0]["trigger"] = None
    with pytest.raises(checks.PayloadError, match="holds values"):
        checks.check(tables)


def test_run_uses_no_network_and_writes_nothing_in_the_raw_folder(world):
    before = guards.snapshot(world.dirs.raw)
    with guards.active(guards.NetworkGuard()):
        with guards.active(guards.WriteGuard(world.dirs.raw, allowed_only=world.artifacts)):
            assert world.run()[0] == 0
    assert guards.snapshot(world.dirs.raw) == before


def test_database_publishing_is_refused(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("HYDROPULSE_DATA_DIR", str(tmp_path / "data"))
    assert pipeline.main([]) == 2
    assert "not authorized" in capsys.readouterr().err


def test_rainfall_export_keeps_missing_values_and_resolution(tmp_path):
    cube = np.full((365, 129, 135), 2.0, dtype="<f4")
    cube[0] = -999.0
    path = tmp_path / "2025.grd"
    cube.tofile(path)
    stations = [{"id": "a", "source_latitude": "17.51", "source_longitude": "78.49"},
                {"id": "b", "source_latitude": "17.52", "source_longitude": "78.48"}]
    manifest = {"md5": "m", "sha256": "s", "acquired_at": "t"}
    meta = rain_export.export(stations, {2025: (path, manifest)}, tmp_path / "out", ISSUED)
    assert (meta["cells"], meta["rows"], meta["missing_rows"]) == (1, 365, 1)
    cells = json.loads((tmp_path / "out" / "cells.json").read_text())
    assert cells[0]["north"] - cells[0]["south"] == 0.25
    assert cells[0]["stations_nearest_this_cell"] == 2
    daily = pd.read_csv(tmp_path / "out" / "daily.csv")
    assert np.isnan(daily["rain_mm"].iloc[0]) and daily["rain_mm"].iloc[1] == 2.0
    with pytest.raises(FileExistsError):
        rain_export.export(stations, {2025: (path, manifest)}, tmp_path / "out", ISSUED)
