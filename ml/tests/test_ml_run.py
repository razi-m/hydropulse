"""T-ML, T-LOCAL and T-RAW-RO for the M1B run."""

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

import guards
import ml_synthetic as s
from hydropulse_ml import config as paths, feasibility, local_run, m1b_run
from hydropulse_ml.identity import source_key, station_id
from hydropulse_ml.station_data import load_station
from synthetic import row, write_csv

STATION = station_id(source_key("HYDERABAD", "Test Station", "17.3", "78.4"))


def write_raw(directory: Path):
    values = s.series("2022-10-01", "2026-11-27")
    rows, number = [], 0
    for day, value in values.items():
        for hour in ("06", "18"):
            number += 1
            rows.append(row(number, time=f"{day:%d-%m-%Y} {hour}:00", value=f"-{value:.3f}"))
    rows.append(row(number + 1, station="Other", lat="17.40000000", time="28-11-2026 00:00"))
    rows.append(row(number + 2, time="01-01-2026 12:00", value="1"))
    write_csv(directory / "a.csv", rows)
    return directory


@pytest.fixture(scope="module")
def raw(tmp_path_factory):
    return write_raw(tmp_path_factory.mktemp("raw"))


def config(**grid):
    return {**s.config(**grid), "station_id": STATION}


def go(raw, artifacts, name="m1b", **options):
    options.setdefault("config", config())
    options.setdefault("version", "test")
    return m1b_run.run(raw, artifacts / name, artifacts_root=artifacts, notes={}, **options)


def test_station_loader_matches_the_full_pipeline(raw, tmp_path):
    local_run.run(raw, tmp_path / "full", artifacts_root=tmp_path, targets=[])
    full = pd.read_csv(tmp_path / "full" / "daily" / "daily_levels.csv", parse_dates=["day"])
    data = load_station(raw, STATION)
    mine = data.daily_levels.reset_index(drop=True)
    theirs = full[full["station_id"] == STATION].reset_index(drop=True)
    assert data.as_of == pd.Timestamp("2026-11-28")  # newest day of any station
    assert mine["day"].tolist() == theirs["day"].tolist()
    assert mine["n_readings"].tolist() == theirs["n_readings"].tolist()
    assert mine["median_depth_m"].to_numpy() == pytest.approx(
        theirs["median_depth_m"].to_numpy(), abs=0.00051)
    assert data.source_key.startswith("HYDERABAD|Test Station|")


def test_unknown_station_is_an_error(raw):
    with pytest.raises(ValueError):
        load_station(raw, "st_000000000000")


def test_run_writes_outputs_and_is_reproducible(raw, tmp_path):
    one = go(raw, tmp_path, "one")
    two = go(raw, tmp_path, "two")
    assert one["model_version"]["id"] == two["model_version"]["id"]
    assert one["model_version"]["model_sha256"] == two["model_version"]["model_sha256"]
    assert one == two
    names = sorted(p.relative_to(tmp_path / "one").as_posix()
                   for p in (tmp_path / "one").rglob("*.*"))
    assert {"report.json", "frozen_configuration.json", "backtest_development.csv",
            "backtest_calibration.csv", "backtest_evaluation.csv", "warning_evaluation.csv",
            "backtest.png"} <= set(names)
    for name in names:
        assert (tmp_path / "one" / name).read_bytes() == (tmp_path / "two" / name).read_bytes()
    version = one["model_version"]
    assert version["training_label_source"] == "none" and version["scope"] == "single_station"
    assert one["outlook"]["model_version_id"] == version["id"]
    assert one["label"] == "retrospective (latest-revision data)"
    assert not one["evaluation_reused"]


def test_changed_configuration_after_evaluation_is_labelled(raw, tmp_path):
    go(raw, tmp_path)
    assert not go(raw, tmp_path)["evaluation_reused"]
    assert go(raw, tmp_path, config=config(max_depth=[3]))["evaluation_reused"]


def test_output_must_stay_in_artifacts(raw, tmp_path):
    with pytest.raises(local_run.OutputLocationError):
        m1b_run.run(raw, tmp_path / "elsewhere", artifacts_root=tmp_path / "artifacts",
                    config=config(), notes={}, version="test")


def test_code_version_marks_local_changes(tmp_path):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c",
                        "user.email=t@example.invalid", *args], check=True, capture_output=True)

    git("init", "-q")
    (tmp_path / "ml" / "hydropulse_ml").mkdir(parents=True)
    (tmp_path / "ml" / "hydropulse_ml" / "a.py").write_text("1")
    git("add", "-A")
    git("commit", "-q", "-m", "c")
    clean = m1b_run.code_version(tmp_path)
    assert len(clean) == 40
    (tmp_path / "ml" / "hydropulse_ml" / "a.py").write_text("2")
    assert m1b_run.code_version(tmp_path).startswith("uncommitted-")


def test_committed_configuration_matches_the_approved_decisions():
    approved = m1b_run.load_config()
    assert approved["min_training_rows"] == 150 and approved["cutoff_weekday"] == 0
    assert approved["station_id"] == "st_9635c3144c9d"
    assert approved["interval"]["min_errors"] == 30
    assert approved["gate"] == {"min_nonoverlap_windows": 15, "max_ratio": 0.95,
                                "near_zero_persistence_m": 0.01}
    assert approved["grid"]["feature_set"] == ["core", "long"]
    assert feasibility.PERIODS["development"] == ("2023-01-01", "2025-03-31")


def test_run_makes_no_network_call_and_no_write_outside_artifacts(raw, tmp_path):
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    go(raw, artifacts, "warm")  # let libraries finish their lazy imports
    before = guards.snapshot(raw)
    network, writes = guards.NetworkGuard(), guards.WriteGuard(raw, allowed_only=artifacts)
    with guards.active(network), guards.active(writes):
        go(raw, artifacts)
    assert network.violations == [] and writes.violations == [] and writes.writes
    assert guards.snapshot(raw) == before


def test_m1b_in_a_fresh_process_loads_no_network_or_database_library(raw, tmp_path):
    tests = Path(__file__).resolve().parent
    script = (
        "import json, sys\n"
        f"sys.path[:0] = [{str(tests.parent)!r}, {str(tests)!r}]\n"
        "from pathlib import Path\n"
        "import guards\n"
        "from local_probe_constants import FORBIDDEN_MODULES\n"
        "import test_ml_run as t\n"
        "guard = guards.NetworkGuard()\n"
        "with guards.active(guard):\n"
        f"    t.go(Path({str(raw)!r}), Path({str(tmp_path)!r}))\n"
        "print(json.dumps([guard.violations, sorted(m for m in sys.modules "
        "if m.split('.')[0] in FORBIDDEN_MODULES)]))\n")
    done = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True, text=True,
                          timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    assert json.loads(done.stdout.strip().splitlines()[-1]) == [[], []]


@pytest.mark.realdata
def test_real_m1b_run_leaves_originals_unchanged_and_reproduces_the_official_run():
    raw_directory = paths.raw_dir()
    if not raw_directory.is_dir() or not list(raw_directory.glob("*.csv")):
        pytest.fail(f"mandatory test: original datasets not found in {raw_directory}")
    official = paths.ARTIFACTS_ROOT / "m1b" / "report.json"
    if not official.is_file():
        pytest.fail("run `python -m hydropulse_ml.m1b_run` on the committed code first")
    expected = json.loads(official.read_text("utf-8"))
    before = guards.snapshot(raw_directory)
    network, writes = guards.NetworkGuard(), guards.WriteGuard(
        raw_directory, allowed_only=paths.ARTIFACTS_ROOT)
    with guards.active(network), guards.active(writes):
        report = m1b_run.run(raw_directory, paths.ARTIFACTS_ROOT / "test-runs" / "m1b",
                             version=expected["code_version"])
    assert network.violations == [] and writes.violations == [] and writes.writes
    assert guards.snapshot(raw_directory) == before
    assert json.loads(json.dumps(report)) == expected
