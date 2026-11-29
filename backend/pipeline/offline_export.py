"""Offline historical snapshot (contract CT-04, ``offline-1``) from the local publication.

    python -m backend.pipeline.offline_export [--generated-at ISO] [--name NAME] [--overwrite]
    python -m backend.pipeline.offline_export --validate <export folder>

Both agents agree CT-02 v1 and CT-04 v1 (TRD section 15.5); production release is
not authorized. ``export_meta.json`` records both facts.
Output goes only under ``ml/artifacts/exports/offline/<name>/``:

    snapshot.json     the CT-04 document, and nothing outside its shape
    export_meta.json  agreement state, provenance and facts the shape has no key for
    SHA256SUMS        checksums of both files

Rows use the column names of the database views (``db/migrations`` 0002 to 0004).
``current_status`` leaves out the six computed read-time columns; the consumer
derives them. Every row comes from the current publication, including station facts
and daily levels (the database keeps those live, so they differ after a rollback).
Only ``refresh_status`` is the store's present state. ``daily_levels`` holds, for
each station, the 400 calendar days ending on its own newest measured day.

Offline identifiers (the local store has no database ids), all decimal strings:
``publication.id`` and every ``publication_id`` are the local publication number;
``current_status.id`` (warning) and ``outlook_id`` are 1-based positions in station
order; ``report_card.id`` is the 1-based position by station and model version.
None of them equals a database identifier.

The same publication, store state and ``--generated-at`` give byte-identical files.
Six-hourly readings and private columns are never read into the output. No
database or network connection is opened and no credential file is read.

Exit codes: 0 done, 1 failed, 3 another run active.
"""

import argparse
import hashlib
import json
import math
import os
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from . import _ml  # noqa: F401
from hydropulse_ml import config as ml_paths

from .payload import IST
from .store import LockHeld, Store, StoreError

SCHEMA_VERSION = "offline-1"
AGREEMENT = "both agents agree v1; production release not authorized"
HISTORY_DAYS = 400
OUTPUT_ROOT = ml_paths.ARTIFACTS_ROOT / "exports" / "offline"
SNAPSHOT, META, SUMS = "snapshot.json", "export_meta.json", "SHA256SUMS"
MAPPABLE = ("plausible", "confirmed")

# Column name and type, in view order. A trailing "!" means never null.
# Types: id (decimal string), text, int, num, bool, date, time, json.
PUBLICATION = (("id", "id!"), ("processing_fingerprint", "text!"), ("published_at", "time!"),
               ("note", "text"))
CURRENT_STATUS = (
    ("area_id", "text!"), ("area_name", "text!"), ("station_id", "text!"),
    ("display_name", "text!"), ("district", "text!"), ("coord_status", "text!"),
    ("coord_source", "text"), ("coord_note", "text"), ("display_latitude", "num"),
    ("display_longitude", "num"), ("quality_note", "text"), ("last_measured_at", "time"),
    ("publication_id", "id!"), ("published_at", "time!"), ("publication_note", "text"),
    ("id", "id"), ("outlook_id", "id"), ("issued_at", "time"), ("measured_at", "time"),
    ("measurement_day", "date"), ("latest_depth_m", "num"), ("baseline_day", "date"),
    ("baseline_depth_m", "num"), ("observed_duration_days", "int"),
    ("observed_window_valid_days", "int"), ("observed_change_m", "num"),
    ("observed_percentile", "num"), ("observed_reference_n", "int"),
    ("observed_reference_years", "int"), ("observed_state", "text"),
    ("forecast_change_m", "num"), ("forecast_percentile", "num"),
    ("forecast_reference_n", "int"), ("forecast_reference_years", "int"),
    ("forecast_state", "text"), ("status", "text"), ("trigger", "text"),
    ("severity_band", "int"), ("observed_evidence", "int"), ("forecast_evidence", "int"),
    ("evidence_band", "text"), ("severity_capped", "bool"), ("missing_days_28", "int"),
    ("season_depth_percentile", "num"), ("l0_stress", "text"), ("catalog_version", "text"),
    ("evidence_reason", "text"), ("status_reason", "text"), ("action_text", "text"),
    ("is_new_watch", "bool"), ("outlook_available", "bool"),
    ("outlook_unavailable_reason", "text"), ("target_day", "date"),
    ("predicted_depth_m", "num"), ("predicted_change_m", "num"), ("interval_lo_m", "num"),
    ("interval_hi_m", "num"), ("model_version_id", "text"))
_NAMES = [name for name, _ in CURRENT_STATUS]
# The columns taken from the warning under their own names.
WARNING_COLUMNS = _NAMES[_NAMES.index("issued_at"):_NAMES.index("outlook_available")]
DAILY_LEVELS = (("station_id", "text!"), ("day", "date!"), ("median_depth_m", "num!"),
                ("n_readings", "int!"), ("n_flagged", "int!"))
EVALUATION = (
    ("station_id", "text!"), ("model_version_id", "text"), ("outcome", "text!"),
    ("outcome_reason", "text!"), ("n_cutoffs_eval", "int"), ("n_nonoverlap_eval", "int"),
    ("mae_xgb_m", "num"), ("mae_persistence_m", "num"), ("mae_last_year_m", "num"),
    ("mae_ratio", "num"), ("mae_ratio_ci_lo", "num"), ("mae_ratio_ci_hi", "num"),
    ("skill", "num"), ("n_calibration_errors", "int"), ("interval_lo_m", "num"),
    ("interval_hi_m", "num"), ("interval_coverage_eval", "num"), ("error_quantiles", "json"),
    ("exceedance_reliability", "json"), ("warning_eval", "json"),
    ("evaluation_reused", "bool!"), ("label", "text!"))
MODEL = (
    ("algorithm", "text"), ("purpose", "text"), ("training_label_source", "text"),
    ("scope", "text"), ("training_subset_fingerprint", "text"),
    ("cleaning_config_version", "text"), ("feature_config_version", "text"),
    ("model_config_version", "text"), ("params", "json"), ("seed", "int"),
    ("training_cutoff", "date"), ("code_version", "text"), ("periods", "json"),
    ("backtest_summary", "json"))
REPORT_CARD = ((("id", "id!"), ("publication_id", "id!")) + EVALUATION + MODEL
               + (("model_created_at", "time"),))
SNAPSHOTS = (("resource_id", "text!"), ("md5", "text!"), ("source_last_modified", "time"),
             ("fetched_at", "time!"), ("latest_measured_at", "time"),
             ("validation_status", "text!"))
REFRESH_STATUS = (
    ("resource_id", "text!"), ("resource_label", "text!"), ("last_attempt_at", "time"),
    ("last_attempt_status", "text"), ("last_success_at", "time"),
    ("last_source_change_at", "time"), ("latest_downloaded_md5", "text"),
    ("latest_validated_md5", "text"), ("latest_published_md5", "text"),
    ("latest_measured_at", "time"))
COLLECTIONS = {"current_status": CURRENT_STATUS, "daily_levels": DAILY_LEVELS,
               "report_card": REPORT_CARD, "snapshots": SNAPSHOTS,
               "refresh_status": REFRESH_STATUS}
UNIQUE = {"current_status": (("area_id",), ("station_id",)),
          "daily_levels": (("station_id", "day"),),
          "report_card": (("id",), ("station_id", "model_version_id")),
          "snapshots": (("resource_id", "md5"),), "refresh_status": (("resource_id",),)}
TOP_LEVEL = ("schema_version", "generated_at", "is_historical_example", "publication",
             *COLLECTIONS)
ENUMS = {
    "coord_status": ("unverified", "plausible", "conflict", "confirmed"),
    "status": ("watch", "no_unusual_decline", "insufficient_data"),
    "trigger": ("observed", "forecast", "both"),
    "observed_state": ("unusual", "normal", "unavailable"),
    "forecast_state": ("unusual", "normal", "unavailable"),
    "evidence_band": ("low", "medium", "high"),
    "l0_stress": ("high", "elevated", "normal", "not_assessable"),
    "outcome": ("passed", "failed", "training_unavailable"),
}
FORBIDDEN_KEYS = frozenset((
    "local_path", "artifact_path", "error", "errors", "source_key", "snapshot_id",
    "source_url", "validation_note", "readings", "quality_flag", "run_id", "provider_message_id"))
LOCAL_PATH = re.compile(
    r"(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\|file://|(?:^|\s)/(?:home|Users|tmp|var)/|ml/(?:artifacts|data)/")
DECIMAL_ID = re.compile(r"^[1-9][0-9]*$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class ExportError(RuntimeError):
    """The snapshot can't be produced or written."""


class SnapshotError(ValueError):
    """A snapshot breaks the ``offline-1`` rules."""


# -- building ---------------------------------------------------------------
def _time(text, assume=None):
    """ISO 8601 with offset. ``assume`` is the zone of a source value that states none."""
    if text is None:
        return None
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        if assume is None:
            raise ExportError(f"time without a zone: {text}")
        moment = moment.replace(tzinfo=assume)
    return moment.isoformat()


def _value(value, kind: str):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    kind = kind.rstrip("!")
    if kind == "id":
        return str(int(value))
    if kind == "int":
        if float(value) != int(value):
            raise ExportError(f"not an integer: {value!r}")
        return int(value)
    if kind == "num":
        return float(value)
    if kind == "time":
        return _time(value)
    return value


def _row(columns, values: dict) -> dict:
    """Exactly the listed columns; a column the producer doesn't supply is an error."""
    missing = [name for name, _ in columns if name not in values]
    if missing:
        raise ExportError(f"the publication lacks {', '.join(missing)}")
    return {name: _value(values[name], kind) for name, kind in columns}


def _positions(rows: list) -> dict:
    """``{station id: (offline id, row)}`` in station order."""
    ordered = sorted(rows, key=lambda r: r["station_id"])
    return {r["station_id"]: (number, r) for number, r in enumerate(ordered, 1)}


def _current_status(store: Store, entry: dict, number: str) -> list[dict]:
    stations = {s["id"]: s for s in store.read(entry, "stations")}
    warnings = _positions(store.read(entry, "issued_warnings"))
    outlooks = _positions(store.read(entry, "issued_outlooks"))
    rows = []
    for area in store.read(entry, "areas"):
        station = stations[area["station_id"]]
        if not station["is_pilot"]:
            continue
        warning_id, warning = warnings.get(station["id"], (None, None))
        outlook_id, outlook = outlooks.get(station["id"], (None, None))
        mappable = station["coord_status"] in MAPPABLE
        values = {name: None for name, _ in CURRENT_STATUS}
        if warning is not None:  # every warning column must be present in the payload
            values.update({name: warning[name] for name in WARNING_COLUMNS},
                          id=warning_id, outlook_id=outlook_id)
        if outlook is not None:
            values.update({name: outlook[name] for name in (
                "target_day", "predicted_depth_m", "predicted_change_m", "interval_lo_m",
                "interval_hi_m", "model_version_id")},
                outlook_available=outlook["available"],
                outlook_unavailable_reason=outlook["unavailable_reason"])
        values.update(
            {name: station[name] for name in (
                "display_name", "district", "coord_status", "coord_source", "coord_note",
                "quality_note", "last_measured_at")},
            area_id=area["id"], area_name=area["name"], station_id=station["id"],
            display_latitude=station["display_latitude"] if mappable else None,
            display_longitude=station["display_longitude"] if mappable else None,
            publication_id=number, published_at=entry["published_at"],
            publication_note=entry["note"])
        rows.append(_row(CURRENT_STATUS, values))
    return sorted(rows, key=lambda r: (r["display_name"], r["station_id"]))


def _daily_levels(store: Store, entry: dict, stations: set) -> list[dict]:
    """Per station, the ``HISTORY_DAYS`` calendar days ending on its newest day, inclusive."""
    frame = store.read(entry, "daily_levels")
    frame = frame[frame["station_id"].isin(stations)]
    if frame.empty:
        return []
    day = pd.to_datetime(frame["day"], format="%Y-%m-%d")
    newest = day.groupby(frame["station_id"]).transform("max")
    frame = frame[(newest - day).dt.days < HISTORY_DAYS].sort_values(["station_id", "day"])
    names = [name for name, _ in DAILY_LEVELS]
    return [_row(DAILY_LEVELS, dict(zip(names, values)))
            for values in zip(*(frame[name].tolist() for name in names))]


def _report_card(store: Store, entry: dict, number: str, stations: set) -> list[dict]:
    versions = {v["id"]: v for v in store.read(entry, "model_versions")}
    evaluations = sorted(
        (e for e in store.read(entry, "station_model_evaluations") if e["station_id"] in stations),
        key=lambda e: (e["station_id"], e["model_version_id"] or ""))
    rows = []
    for position, evaluation in enumerate(evaluations, 1):
        version = versions.get(evaluation["model_version_id"])
        if version is None and evaluation["model_version_id"] is not None:
            raise ExportError("an evaluation names a model version the publication lacks")
        model = ({name: None for name, _ in MODEL} | {"model_created_at": None}
                 if version is None else
                 {name: version[name] for name, _ in MODEL}
                 | {"model_created_at": version["created_at"]})
        rows.append(_row(REPORT_CARD, {**evaluation, **model, "id": position,
                                       "publication_id": number}))
    return rows


def _snapshots(store: Store, entry: dict) -> list[dict]:
    held = {(s["resource_id"], s["md5"]): s for s in store.read(entry, "source_snapshots")}
    rows = []
    for link in store.read(entry, "publication_snapshots"):
        source = held[(link["resource_id"], link["md5"])]
        # The portal states no zone for source_last_modified; UTC assumed (TRD 15.3 item 2).
        rows.append(_row(SNAPSHOTS, {**source, "source_last_modified": _time(
            source["source_last_modified"], assume=timezone.utc)}))
    return sorted(rows, key=lambda r: (r["resource_id"], r["md5"]))


def _refresh_status(store: Store) -> list[dict]:
    held = store.refresh_status()
    return [_row(REFRESH_STATUS, held[key]) for key in sorted(held)]


def build(store: Store, generated_at: str) -> tuple[dict, dict]:
    """``(snapshot, facts)`` for the current publication. Call while holding the lock."""
    entry = store.current()
    if entry is None:
        raise ExportError("nothing published yet")
    newest = max(e["publication_id"] for e in store.index()["publications"])
    if not all(r["ok"] for r in store.verify()
               if r["publication_id"] == entry["publication_id"]):
        raise ExportError("the current publication fails its checksum verification")
    number = str(entry["publication_id"])
    current = _current_status(store, entry, number)
    stations = {r["station_id"] for r in current}
    snapshot = {
        "schema_version": SCHEMA_VERSION, "generated_at": _time(generated_at),
        "is_historical_example": True,
        "publication": _row(PUBLICATION, {**entry, "id": number}),
        "current_status": current,
        "daily_levels": _daily_levels(store, entry, stations),
        "report_card": _report_card(store, entry, number, stations),
        "snapshots": _snapshots(store, entry),
        "refresh_status": _refresh_status(store),
    }
    days = [r["day"] for r in snapshot["daily_levels"]]
    facts = {
        "agreement": AGREEMENT,
        "contracts": {"CT-02": "both agents agree v1", "CT-04": "both agents agree v1"},
        "column_source": "database views of migrations 0002 and 0004",
        "publication_number": entry["publication_id"],
        "is_rolled_back": entry["publication_id"] != newest,
        "publication_sums_sha256": entry["sums_sha256"],
        "history": {"days_per_station": HISTORY_DAYS, "earliest_day": min(days, default=None),
                    "latest_day": max(days, default=None),
                    "stations": len({r["station_id"] for r in snapshot["daily_levels"]})},
        "row_counts": {name: len(snapshot[name]) for name in COLLECTIONS},
        "identifiers": "offline only: publication ids are local publication numbers; "
                       "warning, outlook and report_card ids are positions. "
                       "Not database identifiers.",
    }
    return snapshot, facts


# -- validation -------------------------------------------------------------
def _typed(value, kind: str) -> bool:
    if value is None:
        return not kind.endswith("!")
    kind = kind.rstrip("!")
    try:
        if kind == "id":
            return isinstance(value, str) and bool(DECIMAL_ID.match(value))
        if kind == "text":
            return isinstance(value, str)
        if kind == "int":
            return type(value) is int
        if kind == "num":
            return type(value) in (int, float) and math.isfinite(value)
        if kind == "bool":
            return type(value) is bool
        if kind == "date":
            return len(value) == 10 and bool(date.fromisoformat(value))
        if kind == "time":
            return "T" in value and datetime.fromisoformat(value).tzinfo is not None
        return isinstance(value, (dict, list))
    except (TypeError, ValueError):
        return False


def _private(value, where: str, need) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            need(key not in FORBIDDEN_KEYS, f"{where}: private key {key}")
            _private(item, where, need)
    elif isinstance(value, list):
        for item in value:
            _private(item, where, need)
    elif isinstance(value, str):
        need(not LOCAL_PATH.search(value), f"{where}: local path in a value")


def validate(snapshot) -> dict:
    """Raise ``SnapshotError``; return row counts. Unknown versions are rejected first."""
    if not isinstance(snapshot, dict) or snapshot.get("schema_version") != SCHEMA_VERSION:
        found = snapshot.get("schema_version") if isinstance(snapshot, dict) else None
        raise SnapshotError(f"unknown schema_version: {found!r}")
    problems: list = []

    def need(condition, message):
        if not condition and len(problems) < 30:
            problems.append(message)

    def shape(row, columns, where) -> bool:
        names = [name for name, _ in columns]
        if not isinstance(row, dict) or set(row) != set(names):
            need(False, f"{where}: keys differ from the {SCHEMA_VERSION} columns")
            return False
        good = True
        for name, kind in columns:
            ok = _typed(row[name], kind)
            if ok and name in ENUMS and row[name] is not None:
                ok = row[name] in ENUMS[name]
            need(ok, f"{where}.{name}: bad value")
            good = good and ok
        return good

    if set(snapshot) != set(TOP_LEVEL):
        raise SnapshotError("top-level keys differ from offline-1")
    _private(snapshot, "snapshot", need)
    need(_typed(snapshot["generated_at"], "time!"), "generated_at: bad value")
    need(snapshot["is_historical_example"] is True, "is_historical_example must be true")
    publication = snapshot["publication"]
    valid = shape(publication, PUBLICATION, "publication")
    for name, columns in COLLECTIONS.items():
        if not isinstance(snapshot[name], list):
            need(False, f"{name}: not an array")
            valid = False
            continue
        for index, row in enumerate(snapshot[name]):
            valid = shape(row, columns, f"{name}[{index}]") and valid
    if valid:
        for name, keys in UNIQUE.items():
            for key in keys:
                seen = [tuple(r[k] for k in key) for r in snapshot[name]]
                need(len(seen) == len(set(seen)), f"{name}: duplicate {', '.join(key)}")
        for key in ("id", "outlook_id"):
            seen = [r[key] for r in snapshot["current_status"] if r[key] is not None]
            need(len(seen) == len(set(seen)), f"current_status: duplicate {key}")
        for name in ("current_status", "report_card"):
            need(all(r["publication_id"] == publication["id"] for r in snapshot[name]),
                 f"{name}: more than one publication")
        stations = {r["station_id"] for r in snapshot["current_status"]}
        for name in ("daily_levels", "report_card"):
            need(all(r["station_id"] in stations for r in snapshot[name]),
                 f"{name}: station without a current_status row")
        for row in snapshot["current_status"]:
            who = row["station_id"]
            need(row["published_at"] == publication["published_at"]
                 and row["publication_note"] == publication["note"],
                 f"{who}: publication fields differ")
            point = (row["display_latitude"], row["display_longitude"])
            if row["coord_status"] in MAPPABLE:
                need((point[0] is None) == (point[1] is None), f"{who}: half a coordinate")
            else:
                need(point == (None, None), f"{who}: coordinates on an unmappable station")
            if row["outlook_available"] is not True:
                need(all(row[k] is None for k in (
                    "predicted_depth_m", "predicted_change_m", "interval_lo_m",
                    "interval_hi_m")), f"{who}: unavailable outlook holds values")
            if row["outlook_available"] is False:
                need(bool(row["outlook_unavailable_reason"]),
                     f"{who}: unavailable without a reason")
        spans: dict = {}
        for row in snapshot["daily_levels"]:
            spans.setdefault(row["station_id"], []).append(date.fromisoformat(row["day"]))
        need(all((max(d) - min(d)).days < HISTORY_DAYS for d in spans.values()),
             "daily_levels: longer than the history range")
    if problems:
        raise SnapshotError("; ".join(problems))
    return {name: len(snapshot[name]) for name in COLLECTIONS}


def _digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def validate_folder(folder: Path) -> dict:
    """Check the checksum sidecar, then the snapshot."""
    folder = Path(folder)
    try:
        listed = dict(reversed(line.split("  ", 1)) for line in
                      (folder / SUMS).read_text(encoding="utf-8").splitlines())
        if set(listed) != {SNAPSHOT, META}:
            raise SnapshotError("SHA256SUMS must list exactly snapshot.json and export_meta.json")
        contents = {name: (folder / name).read_bytes() for name in listed}
    except (OSError, ValueError) as error:
        raise SnapshotError(f"unreadable export: {error}") from None
    wrong = [name for name, content in contents.items() if _digest(content) != listed[name]]
    if wrong:
        raise SnapshotError(f"checksum mismatch: {', '.join(sorted(wrong))}")
    try:
        snapshot = json.loads(contents[SNAPSHOT].decode("utf-8"))
    except ValueError as error:
        raise SnapshotError(f"snapshot.json is not valid JSON: {error}") from None
    return validate(snapshot)


# -- writing ----------------------------------------------------------------
def _bytes(value, indent=None) -> bytes:
    separators = (",", ":") if indent is None else None
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                       indent=indent, separators=separators) + "\n").encode("utf-8")


def _folder(root: Path, name: str) -> Path:
    if not NAME.match(name) or name.endswith("."):
        raise ExportError("the export name must be a plain folder name")
    root = Path(root).resolve()
    folder = (root / name).resolve()
    if folder.parent != root:
        raise ExportError("the export folder must be directly under the export root")
    if any(part.lower() == "frontend" for part in folder.parts):
        raise ExportError("the exporter never writes into a frontend folder")
    return folder


def export(store: Store, output_root: Path, generated_at: str, name: str | None = None,
           overwrite: bool = False) -> dict:
    """Build, validate and write one export; return its summary."""
    with store.lock():
        snapshot, facts = build(store, generated_at)
    validate(snapshot)
    body = _bytes(snapshot)
    meta = _bytes({**facts, "schema_version": SCHEMA_VERSION,
                   "generated_at": snapshot["generated_at"], "snapshot_bytes": len(body),
                   "snapshot_sha256": _digest(body)}, indent=1)
    files = {SNAPSHOT: body, META: meta}
    files[SUMS] = "".join(f"{_digest(files[n])}  {n}\n" for n in (META, SNAPSHOT)).encode()
    folder = _folder(output_root, name or f"publication-{facts['publication_number']:06d}")
    differs = [n for n, content in files.items()
               if (folder / n).is_file() and (folder / n).read_bytes() != content]
    if differs and not overwrite:
        raise ExportError(f"{folder.name} already holds a different export; "
                          "choose another --name or pass --overwrite")
    folder.mkdir(parents=True, exist_ok=True)
    for filename, content in files.items():  # the checksum file is replaced last
        temporary = folder / (filename + ".tmp")
        temporary.write_bytes(content)
        os.replace(temporary, folder / filename)
    validate_folder(folder)
    return {"folder": str(folder), "snapshot_bytes": len(body),
            "snapshot_sha256": _digest(body), **facts}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--generated-at", help="ISO 8601 with offset; default: now (IST)")
    parser.add_argument("--name", help="folder under ml/artifacts/exports/offline/")
    parser.add_argument("--store", default="publications", help="folder under ml/artifacts/")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--validate", metavar="FOLDER", help="check an existing export")
    args = parser.parse_args(argv)
    try:
        if args.validate:
            print(json.dumps(validate_folder(Path(args.validate)), indent=2))
            return 0
        root = (ml_paths.ARTIFACTS_ROOT / args.store).resolve()
        if not root.is_relative_to(ml_paths.ARTIFACTS_ROOT.resolve()):
            raise ExportError("the store must be under ml/artifacts/")
        if not (root / "index.json").is_file():
            raise ExportError("nothing published yet")
        if not OUTPUT_ROOT.resolve().is_relative_to(ml_paths.ARTIFACTS_ROOT.resolve()):
            raise ExportError("the export root must be under ml/artifacts/")
        moment = args.generated_at or datetime.now(IST).replace(microsecond=0).isoformat()
        print(json.dumps(export(Store(root), OUTPUT_ROOT, moment, args.name, args.overwrite),
                         indent=2))
        return 0
    except LockHeld as error:
        print(str(error), file=sys.stderr)
        return 3
    except (ExportError, SnapshotError, StoreError, ValueError, OSError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
