"""T-RAW-RO (mandatory M1A gate test): original datasets are never modified.

Coverage grows with the local processing run; at M1A-01 the run is loading and
station identity.
"""

import os
import shutil

import pytest

import guards
from hydropulse_ml import config
from hydropulse_ml.local_run import run
from synthetic import row, write_csv


@pytest.fixture
def raw(tmp_path):
    directory = tmp_path / "raw"
    write_csv(directory / "a.csv", [row(1)])
    return directory


def _append(raw):
    with open(raw / "a.csv", "ab"):
        pass


def _os_open(raw):
    os.close(os.open(raw / "a.csv", os.O_WRONLY))


OPERATIONS = {
    "overwrite": lambda raw: open(raw / "a.csv", "w"),
    "create": lambda raw: open(raw / "new.csv", "x"),
    "append": _append,
    "update": lambda raw: open(raw / "a.csv", "rb+"),
    "os_open": _os_open,
    "rename_from": lambda raw: os.rename(raw / "a.csv", raw.parent / "moved.csv"),
    "replace_into": lambda raw: os.replace(raw.parent / "other.csv", raw / "a.csv"),
    "remove": lambda raw: os.remove(raw / "a.csv"),
    "unlink": lambda raw: (raw / "a.csv").unlink(),
    "mkdir": lambda raw: (raw / "sub").mkdir(),
    "rmdir": lambda raw: os.rmdir(raw / "empty"),
    "truncate": lambda raw: os.truncate(raw / "a.csv", 0),
    "utime": lambda raw: os.utime(raw / "a.csv"),
    "chmod": lambda raw: os.chmod(raw / "a.csv", 0o444),
    "copy_into": lambda raw: shutil.copyfile(raw.parent / "other.csv", raw / "copy.csv"),
    "move_out": lambda raw: shutil.move(raw / "a.csv", raw.parent / "moved.csv"),
    "rmtree": lambda raw: shutil.rmtree(raw),
}


@pytest.mark.parametrize("operation", OPERATIONS)
def test_write_guard_blocks_every_modification(raw, operation):
    (raw / "empty").mkdir()
    (raw.parent / "other.csv").write_bytes(b"other")
    before = guards.snapshot(raw)
    guard = guards.WriteGuard(raw)
    with guards.active(guard), pytest.raises(guards.GuardViolation):
        OPERATIONS[operation](raw)
    assert guard.violations
    assert guards.snapshot(raw) == before


def test_write_guard_allows_reading_and_outside_writes(raw):
    guard = guards.WriteGuard(raw)
    with guards.active(guard):
        (raw / "a.csv").read_bytes()
        (raw.parent / "out.txt").write_text("ok")
    assert guard.violations == []


def test_write_guard_blocks_writes_outside_the_allowed_root(raw, tmp_path):
    guard = guards.WriteGuard(raw, allowed_only=tmp_path / "artifacts")
    with guards.active(guard), pytest.raises(guards.GuardViolation):
        (tmp_path / "stray.txt").write_text("no")


def test_snapshot_detects_each_recorded_property(raw):
    path = raw / "a.csv"
    before = guards.snapshot(raw)
    info = path.stat()
    os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000_000))
    assert guards.snapshot(raw) != before
    path.write_bytes(path.read_bytes()[:-1] + b"x")  # same size, new content
    os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
    changed = guards.snapshot(raw)
    assert changed["a.csv"][1:] == before["a.csv"][1:]
    assert changed["a.csv"][0] != before["a.csv"][0]
    (raw / "extra").write_bytes(b"")
    assert "extra" in guards.snapshot(raw)


def test_full_local_run_on_synthetic_data(raw, tmp_path):
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    before = guards.snapshot(raw)
    guard = guards.WriteGuard(raw, allowed_only=artifacts)
    with guards.active(guard):
        run(raw, artifacts / "identity", artifacts_root=artifacts)
    assert guard.violations == []
    assert guard.writes, "the guard saw no writes, so it is not observing the run"
    assert guards.snapshot(raw) == before


@pytest.mark.realdata
def test_full_local_run_leaves_original_datasets_unchanged():
    raw_directory = config.raw_dir()
    if not raw_directory.is_dir() or not list(raw_directory.glob("*.csv")):
        pytest.fail(f"mandatory gate test: original datasets not found in {raw_directory}")
    before = guards.snapshot(raw_directory)
    network, writes = guards.NetworkGuard(), guards.WriteGuard(
        raw_directory, allowed_only=config.ARTIFACTS_ROOT)
    with guards.active(network), guards.active(writes):
        manifest = run(raw_directory, config.ARTIFACTS_ROOT / "test-runs" / "t-raw-ro")
    after = guards.snapshot(raw_directory)

    assert writes.violations == [] and network.violations == []
    assert writes.writes, "the guard saw no writes, so it is not observing the run"
    assert after == before, "an original dataset changed"
    assert all(s["station_id"] for s in manifest["audited_stations"]), "audit station missing"
    assert {i["file"]: i["md5"] for i in manifest["inputs"]} == {
        name: values[0] for name, values in before.items() if name.lower().endswith(".csv")}
    assert manifest["rows_read"] == manifest["rows_identified"] + sum(
        manifest["rows_rejected"].values())
