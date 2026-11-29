"""Health report on synthetic stores in temporary folders."""

import hashlib
import json
from collections import namedtuple
from datetime import timedelta

import pytest

from backend.ops import health, retention, sanitize
from test_pipeline import DATASET, ISSUED, network, world  # noqa: F401

Usage = namedtuple("Usage", "total used free")


def plenty(path):
    return Usage(100 * 10 ** 9, 0, 50 * 10 ** 9)


def collected(world, at=ISSUED, ok=True, error=None):
    folder = world.dirs.manifests / "runs"
    folder.mkdir(parents=True, exist_ok=True)
    result = {"dataset": "groundwater", "resource_id": "res-groundwater", "ok": ok}
    if error:
        result["error"] = error
    (folder / f"weekly_{at:%Y%m%dT%H%M%S}.json").write_text(
        json.dumps({"started_at": at.isoformat(), "results": [result]}), encoding="utf-8")


def report(world, at=ISSUED, usage=plenty, **options):
    return health.build(world.store, world.dirs, DATASET, at + timedelta(minutes=1),
                        usage=usage, **options)


def codes(result, level=None):
    return {f["code"] for f in result["findings"] if level in (None, f["level"])}


def snapshot_of(root):
    return {p.relative_to(root).as_posix(): hashlib.md5(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file() and p.name != "lock"}


@pytest.fixture
def published(world):
    world.run()
    collected(world)
    return world


def test_healthy_store_is_ok_and_left_unchanged(published):
    before = snapshot_of(published.root)
    result = report(published)
    assert (result["overall"], result["exit_code"], result["findings"]) == ("ok", 0, [])
    assert snapshot_of(published.root) == before
    assert result["checks"]["publications"]["verification"] == [{"publication_id": 1, "ok": True}]
    assert result["checks"]["snapshots"]["current_publication_inputs"][0]["state"] == "ok"
    text = json.dumps(result)
    assert str(published.root) not in text and published.root.as_posix() not in text
    assert "local_path" not in text


def test_age_of_runs_collection_and_measurements(published):
    result = report(published, ISSUED + timedelta(days=9))
    assert result["exit_code"] == 5  # measurements are older than seven days
    assert "all_measurements_stale" in codes(result, "critical")
    assert {"last_success_overdue", "collection_overdue"} <= codes(result, "attention")
    assert "last_success_old" in codes(report(published, ISSUED + timedelta(days=16)))


def test_empty_and_missing_stores_are_critical(world):
    missing = report(world)
    assert "store_missing" in codes(missing) and missing["exit_code"] == 5
    world.store.root.mkdir(parents=True)
    assert {"no_run_records", "no_publication"} <= codes(report(world), "critical")


def test_failed_run_keeps_publication_and_is_reported(published):
    (published.dirs.raw / "levels.csv").write_bytes(b"changed")
    code, record = published.run(at=ISSUED + timedelta(hours=1))
    assert code == 1
    result = report(published, ISSUED + timedelta(hours=1))
    assert {"last_run_failed", "publication_input_changed"} <= codes(result, "critical")
    assert "source_last_attempt_unsuccessful" in codes(result)
    assert result["checks"]["runs"]["unsuccessful_since_last_success"] == 1
    assert str(published.root) not in json.dumps(result)


def test_quality_gate_failure(published):
    published.source(network(drop=("Falls", "Steady", "Old")))
    assert published.run(at=ISSUED + timedelta(hours=1))[0] == 2
    result = report(published, ISSUED + timedelta(hours=1))
    assert "last_run_quality_gate_failed" in codes(result, "critical")
    assert result["checks"]["runs"]["last_run"]["failed_gates"] == ["missing_station_share"]


def test_interrupted_and_active_runs(published):
    published.store.record_run({"run_id": 9, "status": "running", "started_at": None,
                                "finished_at": None, "dry_run": False})
    assert "run_interrupted" in codes(report(published), "critical")
    with published.store.lock():
        result = report(published)
    assert "run_active" in codes(result) and result["exit_code"] == 0


def test_dry_run_failure_is_attention_and_damaged_lines_are_counted(published):
    published.store.record_run({"run_id": 8, "status": "failed", "dry_run": True,
                                "finished_at": ISSUED.isoformat()})
    with open(published.store.root / "runs.jsonl", "a", encoding="utf-8") as handle:
        handle.write("{torn\n")
    result = report(published)
    assert result["exit_code"] == 4
    assert {"last_dry_run_failed", "damaged_run_lines"} <= codes(result, "attention")


def test_newer_listed_version_and_unpublished_download(published):
    published.metadata("f" * 32)
    result = report(published)
    assert "listed_version_not_in_publication" in codes(result, "attention")
    published.run(at=ISSUED)  # unchanged: the held version is reused and flagged
    assert "newer_version_not_held" in codes(report(published))


def test_damaged_and_rolled_back_publications(published):
    published.source(network() + "\n")
    published.run(at=ISSUED + timedelta(hours=1))
    published.store.rollback(1, "test")
    result = report(published)
    assert "rolled_back" in codes(result, "attention")
    folder = published.store.folder(published.store.entry(2))
    (folder / "tables" / "areas.json").write_text("[]", encoding="utf-8")
    assert "publication_damaged" in codes(report(published), "attention")
    folder = published.store.folder(published.store.entry(1))
    (folder / "SHA256SUMS").write_text("broken", encoding="utf-8")
    assert "current_publication_damaged" in codes(report(published), "critical")


def test_unreadable_index_is_a_finding_not_a_crash(published):
    (published.store.root / "index.json").write_text("{", encoding="utf-8")
    result = report(published)
    assert result["exit_code"] == 5 and "check_failed" in codes(result)
    assert "disk" in result["checks"] and "collection" in result["checks"]


@pytest.mark.parametrize("free, code, exit_code", [
    (4 * 10 ** 9, "disk_below_reserve", 5), (8 * 10 ** 9, "disk_low", 4)])
def test_disk_space(published, free, code, exit_code):
    result = report(published, usage=lambda path: Usage(10 ** 11, 0, free))
    assert code in codes(result) and result["exit_code"] == exit_code


def test_collection_failure_is_reported_without_secrets(published):
    collected(published, ISSUED + timedelta(seconds=1), ok=False,
              error=r"cannot write C:\Users\someone\x.part for +91 98765 43210 "
                    "https://u:pw@host/f?sig=abc")
    result = report(published)
    message = next(f for f in result["findings"] if f["code"] == "source_collection_failed")
    for secret in ("someone", "98765", "pw@", "sig=abc"):
        assert secret not in message["message"]


def test_snapshot_integrity_pins_and_retention(published):
    folder = published.dirs.download / "res-x"
    folder.mkdir(parents=True)
    (folder / "20261101_aa.csv").write_text("data", encoding="utf-8")
    (folder / "bad.20261101T000000.rejected").write_text("x", encoding="utf-8")
    (published.dirs.manifests / "pins.json").write_text(
        json.dumps([{"md5": "0" * 32}]), encoding="utf-8")
    result = report(published)
    assert {"archived_snapshot_damaged", "pinned_file_missing"} <= codes(result, "critical")
    assert "rejected_downloads" in codes(result, "attention")
    skipped = report(published, skip_snapshots=True)
    assert "archived_snapshot_damaged" not in codes(skipped)
    assert "snapshots_not_checked" in codes(skipped, "info")


def test_retention_protects_publication_linked_snapshots_and_deletes_nothing(published):
    linked = published.table("source_snapshots")[0]["md5"]
    folder = published.dirs.download / "res-groundwater"
    folder.mkdir(parents=True)
    for index, md5 in enumerate([linked, "1" * 32, "2" * 32]):
        path = folder / f"2026110{index}_{md5}.csv"
        path.write_text("data", encoding="utf-8")
        path.with_name(path.name + ".manifest.json").write_text(json.dumps(
            {"md5": md5, "acquired_at": f"2026-11-0{index + 1}"}), encoding="utf-8")
    before = snapshot_of(published.root)
    result = retention.report(published.store, published.dirs, keep_newest=1)
    assert [r["md5"] for r in result["snapshots"]["unprotected"]] == ["1" * 32]
    assert result["snapshots"]["by_reason"] == {"newest": 1, "publication-linked": 1,
                                                "unprotected": 1}
    assert snapshot_of(published.root) == before


def test_sanitize():
    cleaned = sanitize.text(r"D:\data\a.csv /home/x/y sb_secret_abc token=abc +919876543210")
    for part in ("data", "/home", "sb_secret_abc", "token=abc", "9876543210"):
        assert part not in cleaned
    keep = "run 12 ended failed at 2026-11-29T05:48:20+05:30 md5 6e2e70cf6688fe2b"
    assert sanitize.text(keep) == keep
    assert sanitize.text("https://nwdp.nwic.gov.in/x.csv") == "https://nwdp.nwic.gov.in/x.csv"


def test_report_name_stays_in_the_folder():
    assert health.report_name("health.json") == "health.json"
    for bad in ("../x.json", "a/b.json", "x.txt"):
        with pytest.raises(Exception):
            health.report_name(bad)
