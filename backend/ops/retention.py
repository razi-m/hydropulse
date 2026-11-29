"""What is held, how large it is and what the proposed retention policy protects.

Report only: nothing is deleted, renamed or written. Unlike
``backend.pipeline.collect retention`` (pins.json only), snapshots linked to any
publication, which include model training inputs, are protected here too, as
TRD section 4 proposes.
"""

from pathlib import Path

from backend.pipeline import archive, collect


def _size(paths) -> dict:
    files = [p for p in paths if p.is_file()]
    return {"files": len(files), "bytes": sum(p.stat().st_size for p in files)}


def publication_md5s(store) -> tuple[set, list]:
    """``(md5s linked to any publication, ids of publications that couldn't be read)``."""
    md5s, unread = set(), []
    for entry in store.index()["publications"]:
        try:
            md5s |= {row["md5"] for row in store.read(entry, "source_snapshots")}
        except (OSError, ValueError, KeyError, TypeError):
            unread.append(entry["publication_id"])
    return md5s, unread


def report(store, dirs, logs: Path | None = None, keep_newest: int = 4) -> dict:
    linked, unread = publication_md5s(store)
    pins = collect.pinned(dirs)
    classified = [row for root in (dirs.download, dirs.rainfall) if root.is_dir()
                  for row in archive.retention_report(root, pins | linked, keep_newest)]
    for row in classified:
        if row["md5"] in linked:
            row["reason"], row["protected"] = "publication-linked", True
        elif row["md5"] in pins:
            row["reason"] = "pinned"
    archived = [p for root in (dirs.download, dirs.rainfall) if root.is_dir()
                for p in root.glob("*/*")]
    snapshots = [p for p in archived if p.suffix not in archive.NOT_SNAPSHOTS]
    runs = store.root / "runs.jsonl"
    held = {
        "archived_snapshots": _size(snapshots),
        "rejected_downloads": _size(p for p in archived if p.suffix == ".rejected"),
        "partial_downloads": _size(p for p in archived if p.suffix == ".part"),
        "saved_portal_metadata": _size((dirs.manifests / "metadata").glob("*.json")),
        "collection_records": _size((dirs.manifests / "runs").glob("*.json")),
        "publications": _size((store.root / "publications").rglob("*")),
        "run_log": {**_size([runs]),
                    "lines": runs.read_bytes().count(b"\n") if runs.is_file() else 0},
        "weekly_logs": _size(logs.glob("weekly_*.log") if logs else []),
        "original_datasets": _size(dirs.raw.glob("*") if dirs.raw.is_dir() else []),
    }
    reasons = {}
    for row in classified:
        reasons[row["reason"] or "unprotected"] = reasons.get(row["reason"] or "unprotected", 0) + 1
    return {
        "policy": f"proposal: keep the newest {keep_newest} per resource plus pinned and "
                  "publication-linked snapshots; originals are never deleted",
        "held": held,
        "snapshots": {
            "classified": len(classified),
            "protected": sum(r["protected"] for r in classified),
            "by_reason": reasons,
            "unprotected": [{"resource_id": r["resource_id"], "md5": r["md5"]}
                            for r in classified if not r["protected"]]},
        "publications_unreadable": unread,
        "automatic_deletion": "none, except the weekly script keeping its newest 52 logs",
    }
