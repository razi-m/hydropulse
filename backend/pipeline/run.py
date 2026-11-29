"""Local measured-only publication pipeline.

    python -m backend.pipeline.run --local-only [--force] [--dry-run] [--trigger manual]
    python -m backend.pipeline.run status
    python -m backend.pipeline.run verify
    python -m backend.pipeline.run rollback <publication_id> --note TEXT
    python -m backend.pipeline.run coordinates

Reads held, checksum-verified source files and writes only under ml/artifacts/.
It opens no database or network connection. Publishing to a database isn't
implemented: it needs agreed contracts, rotated credentials and authorization.

Exit codes: 0 done, 1 failed, 2 usage or quality gate failed, 3 another run active.
"""

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from . import _ml  # noqa: F401
from hydropulse_ml import config as ml_paths
from hydropulse_ml.local_run import check_output_dir, station_notes
from hydropulse_ml.model import canonical_json
from hydropulse_ml.validation import CleaningConfig

from . import checks, config as data_config, evaluations, ingest, payload, readtime, sources
from .store import LockHeld, Store, StoreError

SETTINGS = Path(__file__).resolve().parents[1] / "config" / "pipeline.json"
RULES_VERSION = "warning-rules-v2"
COORDINATES = ml_paths.ML_ROOT / "coordinate_decisions.json"
DONE, FAILED, GATE, BUSY = 0, 1, 2, 3


def load_settings(path: Path = SETTINGS) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def coordinate_decisions(path: Path = COORDINATES) -> dict:
    """Approved coordinate classifications by station id."""
    return json.loads(path.read_text(encoding="utf-8"))["stations"] if path.is_file() else {}


def now_ist() -> datetime:
    return datetime.now(payload.IST).replace(microsecond=0)


def fingerprint(selected: list, settings: dict, notes: dict, evaluation: dict | None,
                coordinates: dict) -> str:
    """TRD section 4 step 3, extended with everything else that changes the outputs."""
    version = (evaluation or {}).get("model_version", {})
    parts = {
        "sources": sorted([s.resource_id, s.md5] for s in selected),
        "cleaning_config": CleaningConfig().as_dict(),
        "feature_config_version": version.get("feature_config_version"),
        "model_config_version": version.get("model_config_version"),
        "pipeline_config": hashlib.sha256(canonical_json(settings).encode()).hexdigest(),
        "station_notes": hashlib.sha256(canonical_json(notes).encode()).hexdigest(),
        "coordinates": hashlib.sha256(canonical_json(coordinates).encode()).hexdigest(),
        "evaluation": None if evaluation is None else hashlib.sha256(
            canonical_json(evaluation["evaluation"]).encode()).hexdigest(),
        "warning_rules": RULES_VERSION, "payload_schema": payload.SCHEMA_VERSION,
    }
    return hashlib.sha256(canonical_json(parts).encode()).hexdigest()


def sanitise(error: BaseException, roots: list) -> str:
    """An error message without local paths."""
    text = f"{type(error).__name__}: {error}"
    for root in sorted((str(r) for r in roots), key=len, reverse=True):
        for form in (root, root.replace("\\", "\\\\"), root.replace("\\", "/")):
            text = text.replace(form, "<dir>")
    return text[:500]


def _extra_snapshots(dirs, evaluation: dict | None, dataset: str, selected: list) -> list:
    """Snapshot rows for model-training files that are no longer publication inputs."""
    if evaluation is None:
        return []
    wanted = set(evaluation["source_md5s"]) - {s.md5 for s in selected}
    rows = []
    originals = sources.originals_by_md5(dirs.raw) if wanted else {}
    for result in sources.saved_metadata(dirs.manifests, dataset):
        for resource in sources.ckan.resources(result):
            md5 = (resource.publisher_md5 or "").lower()
            if md5 not in wanted:
                continue
            held = sources.held(dirs, originals, resource.resource_id, [resource])
            if held is None:
                continue
            wanted.discard(md5)
            rows.append({
                "resource_id": held.resource_id, "md5": md5, "source_url": held.source_url,
                "size_bytes": held.size_bytes,
                "source_last_modified": held.source_last_modified,
                "fetched_at": held.fetched_at, "local_path": str(held.path),
                "latest_measured_at": None, "validation_status": "valid",
                "validated_at": None, "validation_note": "training input of an evaluated model",
                "retained": True})
    return rows


def _refresh(store: Store, selected: list, record: dict, published: dict | None,
             ingested=None) -> None:
    """TRD section 4 step 8: runs after every run, including skipped and failed ones."""
    rows = store.refresh_status()
    now = record["finished_at"]
    latest = {} if ingested is None else {
        i["source"].resource_id: payload.timestamp(i["latest_measured_at"])
        for i in ingested.snapshots}
    if not selected:  # the inputs couldn't even be chosen
        for row in rows.values():
            row.update(last_attempt_at=now, last_attempt_status=record["status"])
    for source in selected:
        row = rows.get(source.resource_id) or {
            "resource_id": source.resource_id, "resource_label": source.name,
            "last_success_at": None, "last_source_change_at": None,
            "latest_downloaded_md5": None, "latest_validated_md5": None,
            "latest_published_md5": None, "latest_measured_at": None}
        if row["latest_downloaded_md5"] != source.md5:
            row.update(latest_downloaded_md5=source.md5, last_source_change_at=now)
        row.update(last_attempt_at=now, last_attempt_status=record["status"],
                   newer_version_published=source.newer_published)
        if record["status"] in ("succeeded", "skipped_unchanged"):
            row["last_success_at"] = now
        if record["status"] == "succeeded" and ingested is not None:
            row["latest_validated_md5"] = source.md5
            row["latest_measured_at"] = latest.get(source.resource_id)
        if published is not None:
            row["latest_published_md5"] = source.md5
        rows[source.resource_id] = row
    store.write_refresh_status(rows)


def run(store: Store, dirs, settings: dict, trigger: str = "manual", force: bool = False,
        dry_run: bool = False, issued: datetime | None = None,
        artifacts_root: Path = ml_paths.ARTIFACTS_ROOT,
        notes: dict | None = None,
        coordinates: dict | None = None) -> tuple[int, dict]:
    notes = station_notes() if notes is None else notes
    roots = [dirs.raw, dirs.download, dirs.manifests, store.root, artifacts_root,
             Path(__file__).resolve().parents[2]]
    with store.lock():
        started = issued or now_ist()
        recovered = store.recover(started.isoformat())
        record = {"run_id": store.next_run_id(), "trigger": trigger, "status": "running",
                  "started_at": started.isoformat(), "finished_at": None,
                  "processing_fingerprint": None, "counts": None, "gate_results": None,
                  "note": None, "error": None, "dry_run": dry_run}
        store.record_run(record)
        selected, published, ingested, code = [], None, None, FAILED
        try:
            selected = sources.resolve(dirs, settings["dataset"])
            evaluation = evaluations.load(artifacts_root / settings["evaluation_report"])
            decided = coordinate_decisions() if coordinates is None else coordinates
            mark = fingerprint(selected, settings, notes, evaluation, decided)
            record["processing_fingerprint"] = mark
            done = [e for e in store.index()["publications"]
                    if e["processing_fingerprint"] == mark]
            if done and not force:
                record.update(status="skipped_unchanged",
                              note=f"already published as {done[0]['publication_id']}")
                code = DONE
            else:
                ingested = ingest.ingest(selected, settings["pilot_districts"], notes,
                                         coordinates=decided)
                current = store.current()
                previous = store.read(current, "manifest") if current else None
                gates = ingest.quality_gates(
                    ingested, previous and previous["gate_facts"], settings["gates"])
                record.update(counts=ingested.counts, gate_results=gates)
                if not all(g["passed"] for g in gates.values()):
                    record["status"] = "quality_gate_failed"
                    code = GATE
                else:
                    before = {w["station_id"]: w for w in
                              store.read(current, "issued_warnings")} if current else {}
                    tables = payload.build(
                        ingested, evaluation,
                        _extra_snapshots(dirs, evaluation, settings["dataset"], selected),
                        started, mark, record["run_id"], before, settings["no_model_reason"])
                    row_counts = checks.check(tables)
                    statuses = Counter(w["status"] for w in tables["issued_warnings"])
                    manifest = {
                        "payload_schema": payload.SCHEMA_VERSION,
                        "contract_status": "draft: CT-01, CT-02, CT-10 not agreed",
                        "run_id": record["run_id"], "processing_fingerprint": mark,
                        "published_at": started.isoformat(),
                        "forecast_publication": "none: " + settings["no_model_reason"],
                        "time_zone_assumption": "source times read as IST; not proven",
                        "as_of": str(ingested.as_of.date()),
                        "row_counts": row_counts, "status_counts": dict(statuses),
                        "gate_facts": {
                            "present": sorted(ingested.present),
                            "latest_measured_at": ingested.latest_measured_at.isoformat()},
                    }
                    if dry_run:
                        record.update(status="succeeded", note="dry run: nothing published")
                    elif done:
                        record.update(status="succeeded", note="forced: identical fingerprint "
                                      "already published; checked, not published again")
                    else:
                        published = store.commit(tables, manifest)
                        record["note"] = f"published {published['publication_id']}"
                        record["status"] = "succeeded"
                    record["status_counts"] = dict(statuses)
                    record["row_counts"] = row_counts
                    code = DONE
        except Exception as error:  # a failed run keeps the current publication
            record.update(status="failed", error=sanitise(error, roots))
            code = FAILED
        record["finished_at"] = (issued or now_ist()).isoformat()
        store.record_run(record)
        if not dry_run:
            _refresh(store, selected, record, published, ingested)
    record["recovered_runs"] = [r["run_id"] for r in recovered]
    return code, record


def coordinate_worksheet(store: Store, path: Path) -> int:
    """Evidence record per pilot station (M1C-PreparationRequirements section 2.2)."""
    entry = store.current()
    if entry is None:
        raise StoreError("nothing published yet")
    columns = ["station_id", "source_key", "display_name", "district", "source_latitude",
               "source_longitude", "current_status", "current_note", "evidence_source",
               "evidence_reference", "access_date", "source_identifier", "evidence_latitude",
               "evidence_longitude", "distance_m", "proposed_status", "note", "user_approval"]
    pilot = [s for s in store.read(entry, "stations") if s["is_pilot"]]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, columns, lineterminator="\n")
        writer.writeheader()
        for s in sorted(pilot, key=lambda s: (s["coord_status"] != "conflict", s["district"],
                                              s["display_name"])):
            writer.writerow({**{k: s.get(k) for k in columns if k in s}, "station_id": s["id"],
                             "current_status": s["coord_status"],
                             "current_note": s["coord_note"]})
    return len(pilot)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", nargs="?", default="publish",
                        choices=("publish", "status", "verify", "rollback", "coordinates"))
    parser.add_argument("publication_id", nargs="?", type=int)
    parser.add_argument("--local-only", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--trigger", default="manual", choices=("scheduled", "manual", "initial"))
    parser.add_argument("--note", default="")
    parser.add_argument("--store", default="publications", help="folder under ml/artifacts/")
    args = parser.parse_args(argv)
    try:
        dirs = data_config.load()
        root = check_output_dir(ml_paths.ARTIFACTS_ROOT / args.store, dirs.raw,
                                ml_paths.ARTIFACTS_ROOT)
        store = Store(root)
        if args.command == "publish":
            if not args.local_only:
                print("only --local-only is implemented: database publishing is not authorized",
                      file=sys.stderr)
                return GATE
            code, record = run(store, dirs, load_settings(), args.trigger, args.force,
                               args.dry_run)
            print(json.dumps(record, indent=2))
            return code
        if args.command == "verify":
            results = store.verify()
            print(json.dumps(results, indent=2))
            return DONE if all(r["ok"] for r in results) else FAILED
        if args.command == "rollback":
            if args.publication_id is None:
                print("rollback needs a publication id", file=sys.stderr)
                return GATE
            with store.lock():
                print(json.dumps(store.rollback(args.publication_id, args.note), indent=2))
            return DONE
        if args.command == "coordinates":
            target = ml_paths.ARTIFACTS_ROOT / "coordinates" / "pilot_coordinate_worksheet.csv"
            print(f"{coordinate_worksheet(store, target)} pilot stations -> {target}")
            return DONE
        rows = readtime.current_status(store, now_ist())
        entry = store.current()
        print(json.dumps({
            "publication": entry and {k: entry[k] for k in (
                "publication_id", "published_at", "note")},
            "areas": len(rows),
            "effective_status": dict(Counter(r["effective_status"] for r in rows)),
            "coordinate_status": dict(Counter(r["coord_status"] for r in rows)),
            "mappable_areas": sum(r["display_latitude"] is not None for r in rows),
            "first_rows": [{k: r[k] for k in ("station_id", "display_name", "effective_status",
                                              "effective_reason", "last_measured_at")}
                           for r in rows[:10]]}, indent=2, ensure_ascii=False))
        return DONE
    except LockHeld as error:
        print(str(error), file=sys.stderr)
        return BUSY
    except (StoreError, data_config.ConfigError) as error:
        print(str(error), file=sys.stderr)
        return FAILED
    except OSError as error:  # disk full or permission: say so without local paths
        print(f"{type(error).__name__}: {error.strerror or 'file operation failed'}",
              file=sys.stderr)
        return FAILED


if __name__ == "__main__":
    raise SystemExit(main())
