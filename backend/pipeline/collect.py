"""Snapshot collection. Run on demand; nothing here schedules itself.

    python -m backend.pipeline.collect metadata <dataset>
    python -m backend.pipeline.collect fetch <dataset> [--name-contains TEXT]
    python -m backend.pipeline.collect import <dataset> <file> --resource-id ID --url URL
    python -m backend.pipeline.collect imd-grid <year> [<year> ...]
    python -m backend.pipeline.collect weekly
    python -m backend.pipeline.collect verify
    python -m backend.pipeline.collect retention

Uses no database and no credentials.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import archive, ckan, config, imd
from .fetch import FetchError, Fetcher


def root_for(dirs: config.DataDirs, dataset: str) -> Path:
    return dirs.rainfall if dataset.startswith("rainfall") else dirs.download


def save_metadata(dirs: config.DataDirs, dataset_id: str, result: dict,
                  now: datetime | None = None) -> Path:
    now = now or datetime.now(timezone.utc)
    folder = dirs.manifests / "metadata"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{dataset_id}_{now:%Y%m%dT%H%M%S%fZ}.json"
    with open(path, "x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, ensure_ascii=False)
    return path


def acquire_or_reference(fetcher, resource: archive.Resource, root: Path,
                         dirs: config.DataDirs, **options) -> dict:
    """Don't download a version that is already held as an original (TRD section 4)."""
    if resource.publisher_md5:
        held = archive.original_matching(dirs.raw, resource.publisher_md5.lower())
        if held:
            return {"resource_id": resource.resource_id, "md5": resource.publisher_md5.lower(),
                    "published_modified": resource.published_modified, "reused": True,
                    "path": str(held), "held_as": "original dataset, not copied"}
    return archive.acquire(fetcher, resource, root, dirs.manifests, **options)


# What a weekly run collects. Names filter the resources of a dataset.
WEEKLY = (("groundwater", ()), ("rainfall-telangana", ()), ("rainfall-cwc", ("Telangana",)),
          ("rainfall-imd", ("DistrictWise",)))


def pinned(dirs: config.DataDirs) -> set[str]:
    """Checksums of evaluation-critical snapshots (``manifests/pins.json``)."""
    path = dirs.manifests / "pins.json"
    if not path.is_file():
        return set()
    return {item["md5"] for item in json.loads(path.read_text(encoding="utf-8"))}


def weekly(fetcher, dirs: config.DataDirs, base: str = ckan.BASE,
           now: datetime | None = None) -> dict:
    """Collect the current version of every weekly source; one failure doesn't stop others.

    Run by hand. Nothing here schedules itself.
    """
    now = now or datetime.now(timezone.utc)
    results = []
    for dataset, words in WEEKLY:
        dataset_id = ckan.DATASETS[dataset]
        try:
            result = ckan.package(fetcher, dataset_id, base)
            save_metadata(dirs, dataset_id, result, now)
            chosen = [r for r in ckan.resources(result)
                      if all(w.lower() in r.name.lower() for w in words)]
            if not chosen:
                raise FetchError("no resource matches")
        except (FetchError, archive.ArchiveError) as error:
            results.append({"dataset": dataset, "ok": False, "error": str(error)})
            continue
        for resource in chosen:
            entry = {"dataset": dataset, "resource_id": resource.resource_id,
                     "published_modified": resource.published_modified}
            try:
                done = acquire_or_reference(fetcher, resource, root_for(dirs, dataset), dirs)
                entry.update(ok=True, md5=done["md5"], reused=done["reused"],
                             path=done["path"], coverage=done.get("coverage"))
            except (FetchError, archive.ArchiveError) as error:
                entry.update(ok=False, error=str(error))
            results.append(entry)
    run = {"started_at": now.isoformat(timespec="seconds"), "results": results}
    folder = dirs.manifests / "runs"
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / f"weekly_{now:%Y%m%dT%H%M%S%fZ}.json", "x", encoding="utf-8",
              newline="\n") as handle:
        json.dump(run, handle, indent=2)
    return run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("metadata", "fetch", "import"):
        command = commands.add_parser(name)
        command.add_argument("dataset", choices=sorted(ckan.DATASETS))
        command.add_argument("--attempts", type=int, default=5)
        if name == "fetch":
            command.add_argument("--name-contains", action="append", default=[])
        if name == "import":
            command.add_argument("file", type=Path)
            command.add_argument("--resource-id", required=True)
            command.add_argument("--url", required=True)
            command.add_argument("--publisher-md5")
            command.add_argument("--published-modified")
            command.add_argument("--licence")
    grid = commands.add_parser("imd-grid")
    grid.add_argument("years", type=int, nargs="+")
    grid.add_argument("--attempts", type=int, default=5)
    weekly_command = commands.add_parser("weekly")
    weekly_command.add_argument("--attempts", type=int, default=5)
    commands.add_parser("verify")
    commands.add_parser("retention")
    args = parser.parse_args(argv)
    dirs = config.load()

    if args.command == "verify":
        results = [r for root in (dirs.download, dirs.rainfall) if root.is_dir()
                   for r in archive.verify(root)]
        print(json.dumps(results, indent=2))
        return 0 if all(r["ok"] for r in results) else 1

    if args.command == "weekly":
        run = weekly(Fetcher(attempts=args.attempts), dirs)
        print(json.dumps(run, indent=2))
        return 0 if all(r["ok"] for r in run["results"]) else 1

    if args.command == "retention":
        pins = pinned(dirs)
        print(json.dumps([r for root in (dirs.download, dirs.rainfall) if root.is_dir()
                          for r in archive.retention_report(root, pins)], indent=2))
        return 0

    if args.command == "imd-grid":
        fetcher, failed = Fetcher(attempts=args.attempts), 0
        for year in args.years:
            resource = imd.resource(year)
            try:
                done = archive.find_by_resource(dirs.rainfall, resource.resource_id) \
                    or archive.acquire(fetcher, resource, dirs.rainfall, dirs.manifests)
                print(json.dumps(done, indent=2))
            except (FetchError, archive.ArchiveError) as error:
                failed += 1
                print(f"{year}: {error}", file=sys.stderr)
        return 1 if failed else 0

    dataset_id = ckan.DATASETS[args.dataset]
    root = root_for(dirs, args.dataset)
    try:
        if args.command == "import":
            resource = archive.Resource(
                dataset_id, args.resource_id, args.url, args.file.name,
                args.file.suffix.lstrip(".").lower() or "csv", args.publisher_md5,
                args.published_modified, licence=args.licence)
            print(json.dumps(archive.import_file(args.file, resource, root, dirs.manifests),
                             indent=2))
            return 0
        fetcher = Fetcher(attempts=args.attempts)
        result = ckan.package(fetcher, dataset_id)
        saved = save_metadata(dirs, dataset_id, result)
        listed = ckan.resources(result)
        if args.command == "metadata":
            print(json.dumps({"saved": str(saved),
                              "resources": [vars(r) for r in listed]}, indent=2))
            return 0
        chosen = [r for r in listed
                  if all(t.lower() in r.name.lower() for t in args.name_contains)]
        if not chosen:
            print("no resource matches", file=sys.stderr)
            return 2
        failed = 0
        for resource in chosen:
            try:
                done = acquire_or_reference(fetcher, resource, root, dirs)
                print(json.dumps(done, indent=2))
            except (FetchError, archive.ArchiveError) as error:
                failed += 1
                print(f"{resource.name}: {error}", file=sys.stderr)
        return 1 if failed else 0
    except (FetchError, archive.ArchiveError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
