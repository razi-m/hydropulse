"""Health of the local pipeline, read from what it has recorded.

    python -m backend.ops.health [--skip-snapshots] [--out NAME.json] [--store publications]

Read-only apart from an optional report file under ``ml/artifacts/health/``. No
network, database or credential, and nothing is sent anywhere: whoever runs it
reads the report and the exit code.

Exit codes: 0 healthy; 4 attention needed; 5 critical; 1 the check couldn't run;
2 usage.
"""

import argparse
import json
import re
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from backend.pipeline import _ml  # noqa: F401
from backend.pipeline import archive, ckan, collect, config as data_config, readtime, sources
from backend.pipeline import run as pipeline
from backend.pipeline.store import LockHeld, Store
from hydropulse_ml import config as ml_paths, watch
from hydropulse_ml.local_run import check_output_dir

from . import retention, sanitize

SCHEMA = "health-1"
OK, INFO, ATTENTION, CRITICAL = "ok", "info", "attention", "critical"
ORDER = (OK, INFO, ATTENTION, CRITICAL)
EXIT = {OK: 0, ATTENTION: 4, CRITICAL: 5}
COULD_NOT_RUN = 1
GOOD_RUNS = ("succeeded", "skipped_unchanged")
BAD_RUNS = ("failed", "quality_gate_failed")

# Proposals, not approved values. Measurement staleness is TRD 5.3.5 (7 days).
RUN_OVERDUE_DAYS = 8          # weekly cadence plus one day
RUN_CRITICAL_DAYS = 15        # two cycles missed
DISK_CRITICAL_BYTES = archive.MIN_FREE_BYTES  # the collector refuses downloads below this
DISK_ATTENTION_BYTES = 2 * archive.MIN_FREE_BYTES


class Findings(list):
    def add(self, check: str, level: str, code: str, message: str) -> None:
        self.append({"check": check, "level": level, "code": code, "message": message})


def _age_days(text: str | None, now: datetime) -> float | None:
    if not text:
        return None
    then = datetime.fromisoformat(text)
    if then.tzinfo is None:
        then = then.replace(tzinfo=now.tzinfo)
    return round((now - then).total_seconds() / 86400, 2)


def _active(store: Store) -> bool:
    """Whether a run holds the lock. Only probed when a run is recorded as running."""
    try:
        with store.lock():
            return False
    except LockHeld:
        return True


def check_runs(store, now, found, **_) -> dict:
    path = store.root / "runs.jsonl"
    if not path.is_file():
        found.add("runs", CRITICAL, "no_run_records", "No pipeline run is recorded")
        return {"recorded": 0}
    damaged = 0
    for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        if line:
            try:
                json.loads(line)["run_id"]
            except (ValueError, KeyError, TypeError):
                damaged += 1
    runs = [r for _, r in sorted(store.runs().items())]
    real = [r for r in runs if not r.get("dry_run")]
    finished = [r for r in real if r["status"] != "running"]
    good = [r for r in finished if r["status"] in GOOD_RUNS]
    last = finished[-1] if finished else None
    last_good = good[-1] if good else None
    since = [r for r in finished if last_good is None or r["run_id"] > last_good["run_id"]]
    age = _age_days(last_good and last_good["finished_at"], now)
    if damaged:
        found.add("runs", ATTENTION, "damaged_run_lines", f"{damaged} unreadable run log lines")
    if any(r["status"] == "running" for r in runs):
        if _active(store):
            found.add("runs", INFO, "run_active", "A run is in progress")
        else:
            found.add("runs", CRITICAL, "run_interrupted",
                      "A run is recorded as running but none holds the lock; "
                      "the next run resolves it")
    if last_good is None:
        found.add("runs", CRITICAL, "never_succeeded", "No successful run is recorded")
    elif age > RUN_CRITICAL_DAYS:
        found.add("runs", CRITICAL, "last_success_old",
                  f"Last successful run was {age} days ago")
    elif age > RUN_OVERDUE_DAYS:
        found.add("runs", ATTENTION, "last_success_overdue",
                  f"Last successful run was {age} days ago")
    if last and last["status"] in BAD_RUNS:
        found.add("runs", CRITICAL, "last_run_" + last["status"],
                  f"Run {last['run_id']} ended {last['status']}; "
                  "the current publication was kept")
    elif last and last["status"] == "abandoned":
        found.add("runs", ATTENTION, "last_run_abandoned",
                  f"Run {last['run_id']} was abandoned after a crash")
    dry = [r for r in runs if r.get("dry_run")]
    if dry and dry[-1]["status"] in BAD_RUNS \
            and (last is None or dry[-1]["run_id"] > last["run_id"]):
        found.add("runs", ATTENTION, "last_dry_run_failed",
                  f"Dry run {dry[-1]['run_id']} ended {dry[-1]['status']}")

    def brief(r):
        if r is None:
            return None
        failed = [k for k, v in (r.get("gate_results") or {}).items() if not v["passed"]]
        return {"run_id": r["run_id"], "status": r["status"], "trigger": r.get("trigger"),
                "finished_at": r.get("finished_at"), "error": r.get("error"),
                "failed_gates": failed}

    return {"recorded": len(runs), "damaged_lines": damaged,
            "by_status": dict(Counter(r["status"] for r in runs)),
            "dry_runs": len(dry), "last_run": brief(last), "last_success": brief(last_good),
            "days_since_last_success": age,
            "unsuccessful_since_last_success": len(since)}


def check_refresh(store, now, found, **_) -> dict:
    rows = store.refresh_status()
    if not rows:
        found.add("refresh", ATTENTION, "no_refresh_status", "No refresh status is recorded")
    out = []
    for key, row in sorted(rows.items()):
        downloaded = row.get("latest_downloaded_md5")
        if row.get("last_attempt_status") not in GOOD_RUNS:
            found.add("refresh", ATTENTION, "source_last_attempt_unsuccessful",
                      f"Resource {key}: last attempt {row.get('last_attempt_status')}")
        if downloaded != row.get("latest_validated_md5"):
            found.add("refresh", ATTENTION, "downloaded_not_validated",
                      f"Resource {key}: the latest held version isn't validated")
        if downloaded != row.get("latest_published_md5"):
            found.add("refresh", ATTENTION, "downloaded_not_published",
                      f"Resource {key}: the latest held version isn't published")
        if row.get("newer_version_published"):
            found.add("refresh", ATTENTION, "newer_version_not_held",
                      f"Resource {key}: the publisher lists a version that isn't held")
        out.append({"resource_id": key, **{k: row.get(k) for k in (
            "resource_label", "last_attempt_at", "last_attempt_status", "last_success_at",
            "last_source_change_at", "latest_measured_at", "newer_version_published")}})
    return {"resources": out}


def check_publications(store, now, found, **_) -> dict:
    index = store.index()
    entries = index["publications"]
    if index["current"] is None:
        found.add("publications", CRITICAL, "no_publication", "Nothing is published")
        return {"count": len(entries), "current": None}
    current = store.current()
    results = []
    for entry in entries:
        single = Store(store.root)  # verify one at a time: one bad file doesn't hide the rest
        single.index = lambda entry=entry: {"publications": [entry]}
        try:
            ok = single.verify()[0]["ok"]
        except (OSError, ValueError, KeyError):
            ok = False
        results.append({"publication_id": entry["publication_id"], "ok": ok})
        if not ok:
            is_current = entry["publication_id"] == current["publication_id"]
            found.add("publications", CRITICAL if is_current else ATTENTION,
                      "current_publication_damaged" if is_current else "publication_damaged",
                      f"Publication {entry['publication_id']} fails checksum verification")
    newest = max(e["publication_id"] for e in entries)
    if current["publication_id"] != newest:
        found.add("publications", ATTENTION, "rolled_back",
                  f"Publication {current['publication_id']} is current but {newest} is newest")
    folder = store.root / "publications"
    known = {e["folder"] for e in entries}
    stray = sorted(p.name for p in folder.iterdir() if p.name not in known) \
        if folder.is_dir() else []
    if stray:
        found.add("publications", INFO, "uncommitted_folders",
                  f"{len(stray)} folders aren't named by the index and are never read")
    return {"count": len(entries), "newest": newest,
            "current": {k: current[k] for k in ("publication_id", "published_at", "note")},
            "verification": results, "uncommitted_folders": stray}


def check_staleness(store, now, found, **_) -> dict:
    if store.current() is None:
        return {"latest_measured_at": None}
    rows = readtime.current_status(store, now)
    latest = max((r["last_measured_at"] for r in rows if r["last_measured_at"]),
                 key=datetime.fromisoformat, default=None)
    today = now.astimezone(readtime.IST).date()
    age = None if latest is None else \
        (today - datetime.fromisoformat(latest).astimezone(readtime.IST).date()).days
    inputs = sum(not r["input_stale"] for r in rows)
    if age is None or age > watch.STALE_AFTER_DAYS:
        found.add("staleness", CRITICAL, "all_measurements_stale",
                  f"Newest measurement is {age} days old; every area reads Insufficient data")
    elif rows and not inputs:
        found.add("staleness", CRITICAL, "all_published_inputs_stale",
                  "The current publication's inputs are all stale")
    return {"latest_measured_at": latest, "newest_measurement_age_days": age,
            "stale_after_days": watch.STALE_AFTER_DAYS, "areas": len(rows),
            "areas_with_fresh_station": sum(not r["station_stale"] for r in rows),
            "areas_with_fresh_published_input": inputs,
            "effective_status": dict(Counter(r["effective_status"] for r in rows))}


def check_sources(store, now, found, dirs, dataset, **_) -> dict:
    """The newest saved portal listing against the current publication. Offline."""
    history = sources.saved_metadata(dirs.manifests, dataset)
    if not history:
        found.add("sources", ATTENTION, "no_saved_metadata", "No portal metadata is saved")
        return {"saved_metadata": 0}
    entry = store.current()
    published = set() if entry is None else \
        {r["md5"] for r in store.read(entry, "source_snapshots")}
    listed = []
    for resource in ckan.resources(history[0]):
        md5 = (resource.publisher_md5 or "").lower()
        included = bool(md5) and md5 in published
        listed.append({"resource_id": resource.resource_id,
                       "published_modified": resource.published_modified,
                       "in_current_publication": included})
        if md5 and not included:
            found.add("sources", ATTENTION, "listed_version_not_in_publication",
                      f"Resource {resource.resource_id}: the newest saved listing isn't in "
                      "the current publication")
    return {"saved_metadata": len(history), "newest_listing": listed}


def check_collection(store, now, found, dirs, **_) -> dict:
    records = sorted((dirs.manifests / "runs").glob("weekly_*.json"))
    if not records:
        found.add("collection", ATTENTION, "no_collection_record",
                  "No weekly collection is recorded")
        return {"recorded": 0}
    last = json.loads(records[-1].read_text(encoding="utf-8"))
    failed = [r for r in last["results"] if not r.get("ok")]
    age = _age_days(last["started_at"], now)
    for item in failed:
        found.add("collection", ATTENTION, "source_collection_failed",
                  f"{item.get('dataset')} {item.get('resource_id') or ''}: {item.get('error')}")
    if age > RUN_OVERDUE_DAYS:
        found.add("collection", ATTENTION, "collection_overdue",
                  f"Last weekly collection was {age} days ago")
    return {"recorded": len(records), "last_started_at": last["started_at"],
            "days_since_last": age, "results": len(last["results"]), "failed": len(failed)}


def check_disk(store, now, found, dirs, usage=shutil.disk_usage, **_) -> dict:
    out = {}
    for name, path in (("publications", store.root), ("data", dirs.download)):
        while not path.exists() and path != path.parent:
            path = path.parent
        free = usage(path).free
        out[name] = {"free_bytes": free}
        if free < DISK_CRITICAL_BYTES:
            found.add("disk", CRITICAL, "disk_below_reserve",
                      f"{name} drive: {free / 1e9:.1f} GB free; downloads are refused")
        elif free < DISK_ATTENTION_BYTES:
            found.add("disk", ATTENTION, "disk_low", f"{name} drive: {free / 1e9:.1f} GB free")
    return out


def check_snapshots(store, now, found, dirs, skip_snapshots=False, **_) -> dict:
    """Archive checksums, the current publication's inputs and the pinned files."""
    if skip_snapshots:
        found.add("snapshots", INFO, "snapshots_not_checked", "Snapshot checks were skipped")
        return {"checked": False}
    results = [r for root in (dirs.download, dirs.rainfall) if root.is_dir()
               for r in archive.verify(root)]
    for item in results:
        if not item["ok"]:
            found.add("snapshots", CRITICAL, "archived_snapshot_damaged",
                      f"{Path(item['path']).name}: {item.get('problem', 'checksum mismatch')}")
    entry, inputs, seen = store.current(), [], {}
    for row in [] if entry is None else store.read(entry, "source_snapshots"):
        path = Path(row["local_path"])
        if path not in seen:
            seen[path] = archive.digests(path)[0] if path.is_file() else None
        state = ("ok" if seen[path] == row["md5"]
                 else "missing" if seen[path] is None else "changed")
        inputs.append({"resource_id": row["resource_id"], "md5": row["md5"], "state": state})
        if state != "ok":
            found.add("snapshots", CRITICAL, "publication_input_" + state,
                      f"Input of the current publication is {state}: {row['resource_id']}")
    # A pin may name an archived snapshot or a read-only original.
    missing = collect.pinned(dirs) - {Path(r["path"]).stem.rsplit("_", 1)[-1]
                                      for r in results}
    if missing:
        missing -= set(sources.originals_by_md5(dirs.raw))
    for md5 in sorted(missing):
        found.add("snapshots", CRITICAL, "pinned_file_missing",
                  f"A pinned evaluation input isn't held: {md5}")
    return {"checked": True, "archived": len(results),
            "archived_ok": sum(r["ok"] for r in results),
            "current_publication_inputs": inputs, "pinned_missing": len(missing)}


def check_retention(store, now, found, dirs, logs=None, **_) -> dict:
    out = retention.report(store, dirs, logs)
    for name, level in (("rejected_downloads", ATTENTION), ("partial_downloads", INFO)):
        if out["held"][name]["files"]:
            found.add("retention", level, name,
                      f"{out['held'][name]['files']} {name.replace('_', ' ')} are held")
    if out["publications_unreadable"]:
        found.add("retention", ATTENTION, "publication_links_unreadable",
                  "Some publications' snapshot links can't be read; delete nothing")
    return out


CHECKS = (("runs", check_runs), ("refresh", check_refresh),
          ("publications", check_publications), ("staleness", check_staleness),
          ("sources", check_sources), ("collection", check_collection), ("disk", check_disk),
          ("snapshots", check_snapshots), ("retention", check_retention))


def build(store: Store, dirs, dataset: str, now: datetime, **options) -> dict:
    """The report. A check that can't read its input is itself a critical finding."""
    found, checks = Findings(), {}
    roots = (dirs.raw, dirs.download, dirs.rainfall, dirs.manifests, store.root,
             Path(__file__).resolve().parents[2])
    if not store.root.is_dir():
        found.add("publications", CRITICAL, "store_missing",
                  "The publication store doesn't exist")
    for name, function in CHECKS:
        if not store.root.is_dir() and name in ("runs", "refresh", "publications",
                                                "staleness"):
            continue
        try:
            checks[name] = function(store=store, now=now, found=found, dirs=dirs,
                                    dataset=dataset, **options)
        except Exception as error:  # damaged or untrusted records: report and carry on
            found.add(name, CRITICAL, "check_failed",
                      f"The {name} check failed: {type(error).__name__}: {error}")
    overall = max((f["level"] for f in found), key=ORDER.index, default=OK)
    overall = OK if overall == INFO else overall
    found.sort(key=lambda f: -ORDER.index(f["level"]))
    return sanitize.tree({
        "schema": SCHEMA, "checked_at": now.isoformat(timespec="seconds"),
        "overall": overall, "exit_code": EXIT[overall], "findings": list(found),
        "checks": checks, "thresholds": "proposals, except 7-day measurement staleness",
        "delivery": "none: this report is not sent anywhere"}, roots)


def report_name(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}\.json", name):
        raise argparse.ArgumentTypeError("--out takes a plain .json file name")
    return name


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--store", default="publications", help="folder under ml/artifacts/")
    parser.add_argument("--skip-snapshots", action="store_true",
                        help="don't recompute snapshot checksums")
    parser.add_argument("--out", type=report_name, help="also write ml/artifacts/health/NAME")
    args = parser.parse_args(argv)
    try:
        dirs = data_config.load()
        root = check_output_dir(ml_paths.ARTIFACTS_ROOT / args.store, dirs.raw,
                                ml_paths.ARTIFACTS_ROOT)
        report = build(Store(root), dirs, pipeline.load_settings()["dataset"],
                       pipeline.now_ist(), skip_snapshots=args.skip_snapshots,
                       logs=ml_paths.ARTIFACTS_ROOT / "logs")
        output = json.dumps(report, indent=2, ensure_ascii=False)
        if args.out:
            folder = check_output_dir(ml_paths.ARTIFACTS_ROOT / "health", dirs.raw,
                                      ml_paths.ARTIFACTS_ROOT)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / args.out).write_text(output + "\n", encoding="utf-8", newline="\n")
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print(output)
        return report["exit_code"]
    except Exception as error:
        print("health check could not run: "
              + sanitize.text(f"{type(error).__name__}: {error}"), file=sys.stderr)
        return COULD_NOT_RUN


if __name__ == "__main__":
    raise SystemExit(main())
