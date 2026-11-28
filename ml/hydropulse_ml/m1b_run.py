"""Local-only M1B run: train, backtest and evaluate one station.

    cd ml
    .venv\\Scripts\\python -m hydropulse_ml.m1b_run

Reads HYDROPULSE_RAW_DIR read-only and writes only under ml/artifacts/m1b/.
Makes no network or database connection.
"""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy
import pandas as pd
import xgboost

from . import config as paths
from . import evaluation, feasibility, m1b_plots, model
from .local_run import (_json_text, _write_bytes, _write_text, check_output_dir, station_notes)
from .station_data import load_station
from .validation import CleaningConfig

CONFIG_FILE = paths.ML_ROOT / "model_config.json"
CODE_PATHS = ["ml/hydropulse_ml", "ml/model_config.json", "ml/station_notes.json",
              "ml/requirements.lock.txt"]


def load_config(path: Path = CONFIG_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def code_version(repository: Path = paths.REPO_ROOT) -> str:
    """Commit of the code, or ``uncommitted-<hash>`` if the code has local changes."""
    def git(*args):
        return subprocess.run(["git", "-C", str(repository), *args], capture_output=True,
                              text=True, check=True).stdout.strip()
    head = git("rev-parse", "HEAD")
    changes = git("status", "--porcelain", "--untracked-files=all", "--", *CODE_PATHS)
    if not changes:
        return head
    digest = hashlib.sha256((head + changes + git("diff", "--", *CODE_PATHS)).encode("utf-8"))
    return f"uncommitted-{digest.hexdigest()[:12]}"


def config_hash(config: dict) -> str:
    return hashlib.sha256(model.canonical_json(config).encode("utf-8")).hexdigest()[:16]


def record_evaluation(log_path: Path, entry: dict) -> bool:
    """Append to the evaluation log; true if another configuration was evaluated before."""
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.is_file() else []
    reused = any(e["config_hash"] != entry["config_hash"] for e in log)
    log.append({**entry, "evaluation_reused": reused})
    _write_text(log_path, _json_text(log))
    return reused


def _dated(table: pd.DataFrame) -> str:
    out = table.copy()
    for column in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[column]):
            out[column] = out[column].dt.strftime("%Y-%m-%d")
    return out.to_csv(index=False, lineterminator="\n", float_format="%.6f")


def run(raw_dir: Path, output_dir: Path, artifacts_root: Path = paths.ARTIFACTS_ROOT,
        config: dict | None = None, notes: dict | None = None,
        version: str | None = None) -> dict:
    config = load_config() if config is None else config
    notes = station_notes() if notes is None else notes
    output = check_output_dir(output_dir, raw_dir, artifacts_root)
    version = code_version() if version is None else version
    cleaning = CleaningConfig()
    station_id = config["station_id"]

    data = load_station(raw_dir, station_id, cleaning)
    series = feasibility.calendar_series(data.daily_levels)
    output.mkdir(parents=True, exist_ok=True)

    def freeze(selection):
        _write_text(output / "frozen_configuration.json", _json_text({
            "config_hash": config_hash(config), "code_version": version, "config": config,
            "chosen": selection["chosen"], "selection": selection}))

    note = notes.get(station_id, {})
    result = evaluation.evaluate_station(
        series, data.readings, config, data.as_of, note.get("plateau_band_m"), on_frozen=freeze)

    training = result.pop("training")
    model_version = None
    if training["booster"] is not None:
        rows = training["rows"]
        md5s = [i["md5"] for i in data.inputs]
        fingerprint = model.training_subset_fingerprint({station_id: rows})
        identity = dict(
            scope="single_station", station_id=station_id,
            training_subset_fingerprint=fingerprint, source_md5s=md5s,
            cleaning_config_version=cleaning.version,
            feature_config_version=config["feature_config_version"],
            model_config_version=config["model_config_version"], params=training["params"],
            seed=config["seed"], training_cutoff=training["training_cutoff"],
            code_version=version)
        identifier = model.model_version_id(**identity)
        raw_model = bytes(training["booster"].save_raw("json"))
        model_dir = output / "models" / identifier
        model_dir.mkdir(parents=True, exist_ok=True)
        _write_bytes(model_dir / "model.json", raw_model)
        model_version = {
            "id": identifier, "algorithm": "xgboost", "purpose": "forecast",
            "training_label_source": "none", **identity, "training_rows": len(rows),
            "model_sha256": hashlib.sha256(raw_model).hexdigest(),
            "periods": {k: list(v) for k, v in feasibility.PERIODS.items()},
        }
        _write_text(model_dir / "model_version.json", _json_text(model_version))
    outlook = result["outlook"]
    outlook["model_version_id"] = model_version["id"] if model_version else None

    for name, table in result.pop("results").items():
        _write_text(output / f"backtest_{name}.csv", _dated(table))
        if name == "development":
            development = table
        elif name == "calibration":
            calibration = table
        else:
            final = table
    _write_text(output / "warning_evaluation.csv", _dated(result.pop("warning_rows")))
    _write_bytes(output / "backtest.png", m1b_plots.backtest_figure(
        series, {"development": development, "calibration": calibration, "evaluation": final},
        f"{data.source_key.split('|')[1]} {station_id}"))

    report = {
        "task": "M1B", "station_id": station_id, "source_key": data.source_key,
        "as_of": str(data.as_of.date()), "inputs": data.inputs, "code_version": version,
        "config_hash": config_hash(config),
        "environment": {"python": platform.python_version(), "xgboost": xgboost.__version__,
                        "numpy": numpy.__version__, "pandas": pd.__version__},
        "station_note": note.get("quality_note"),
        "label": "retrospective (latest-revision data)",
        "daily_levels": int(series.notna().sum()),
        "model_version": model_version, **result,
    }
    reused = record_evaluation(artifacts_root / "m1b_evaluation_log.json", {
        "config_hash": report["config_hash"], "code_version": version,
        "input_md5s": sorted(i["md5"] for i in data.inputs),
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "output": str(output), "outcome": report["gate"]["outcome"]})
    report["evaluation_reused"] = reused
    model.canonical_json(report)  # refuses NaN and infinity, which are not valid JSON
    _write_text(output / "report.json", _json_text(report))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-subdir", default="m1b", help="directory under ml/artifacts/")
    args = parser.parse_args(argv)
    report = run(paths.raw_dir(), paths.ARTIFACTS_ROOT / args.output_subdir)
    json.dump({k: report[k] for k in ("station_id", "code_version", "gate", "interval",
                                      "evaluation_reused")}, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
