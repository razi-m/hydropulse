"""Immutable snapshot archive with provenance (TRD section 4, M1C preparation).

Layout: ``<root>/<resource_id>/<YYYYMMDD>_<md5>.<ext>`` plus a ``.manifest.json``
beside it. A verified snapshot is never overwritten. Nothing here deletes a
snapshot: retention is reported, not executed.
"""

import csv
import hashlib
import json
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

RESOURCE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
EXTENSION = re.compile(r"^[a-z0-9]{1,8}$")
MIN_FREE_BYTES = 5 * 10 ** 9
MAX_BYTES = 3 * 10 ** 9
NOT_SNAPSHOTS = (".json", ".part", ".rejected", ".tmp")
VERIFIED, UNVERIFIED = "publisher_checksum_matched", "no_publisher_checksum"
REBUILT = "manifest rebuilt after an interrupted write"
TIME_COLUMNS = ("Data Acquisition Time", "Date", "date")
TIME_FORMATS = ("%d-%m-%Y %H:%M", "%d-%m-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d",
                "%d-%m-%Y", "%d/%m/%Y")


class ArchiveError(RuntimeError):
    """A snapshot could not be stored safely."""


@dataclass(frozen=True)
class Resource:
    dataset_id: str
    resource_id: str
    url: str
    name: str
    extension: str = "csv"
    publisher_md5: str | None = None
    published_modified: str | None = None
    published_size: int | None = None
    licence: str | None = None
    form: dict | None = None  # POST fields for publishers that serve files from a form


def digests(path: Path) -> tuple[str, str, int]:
    md5, sha, size = hashlib.md5(), hashlib.sha256(), 0
    with open(path, "rb") as handle:
        while chunk := handle.read(1 << 20):
            md5.update(chunk)
            sha.update(chunk)
            size += len(chunk)
    return md5.hexdigest(), sha.hexdigest(), size


def coverage(path: Path) -> dict | None:
    """First and last measurement time and row count of a CSV; times only are read."""
    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        column = next((header.index(c) for c in TIME_COLUMNS if header and c in header), None)
        if column is None:
            return None
        rows, bad, first, last, chosen = 0, 0, None, None, None
        for row in reader:
            rows += 1
            text = row[column].strip() if column < len(row) else ""
            stamp = None
            for fmt in ([chosen] if chosen else []) + list(TIME_FORMATS):
                try:
                    stamp, chosen = datetime.strptime(text, fmt), fmt
                    break
                except ValueError:
                    continue
            if stamp is None:
                bad += 1
                continue
            first = stamp if first is None or stamp < first else first
            last = stamp if last is None or stamp > last else last
    return {"rows": rows, "unparsed_times": bad,
            "first": None if first is None else first.isoformat(),
            "last": None if last is None else last.isoformat(),
            "time_zone": "not stated by the source"}


def _validate(resource: Resource) -> None:
    if not RESOURCE_ID.match(resource.resource_id) or not EXTENSION.match(resource.extension):
        raise ArchiveError("unsafe resource id or extension")


def find(root: Path, resource_id: str, md5: str) -> Path | None:
    for path in sorted((root / resource_id).glob(f"*_{md5}.*")):
        if path.suffix not in NOT_SNAPSHOTS:
            return path
    return None


def find_by_resource(root: Path, resource_id: str) -> dict | None:
    """The newest verified-intact snapshot of a resource that publishes no checksum.

    Used for closed-year files so they aren't fetched again.
    """
    manifests = sorted((root / resource_id).glob("*.manifest.json"))
    if not manifests:
        return None
    snapshot = manifests[-1].with_name(manifests[-1].name[: -len(".manifest.json")])
    entry = read_manifest(snapshot)
    if not snapshot.is_file() or digests(snapshot)[1] != entry.get("sha256"):
        raise ArchiveError(f"existing snapshot is damaged and was kept: {snapshot}")
    return {**entry, "reused": True, "path": str(snapshot)}


def original_matching(originals: Path, md5: str) -> Path | None:
    """An original dataset with this checksum. Originals are only opened for reading."""
    if not originals.is_dir():
        return None
    for path in sorted(originals.iterdir()):
        if path.is_file() and digests(path)[0] == md5:
            return path
    return None


def _free_bytes(path: Path) -> int:
    return shutil.disk_usage(path).free


def write_new_json(path: Path, value, **options) -> None:
    """Create a JSON file whole or not at all; an existing file is never replaced.

    An interrupted write leaves only a ``.tmp`` file, which nothing reads.
    """
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False, **options)
        handle.flush()
        os.fsync(handle.fileno())
    os.rename(temporary, path)


def _append_catalog(manifests: Path, entry: dict) -> None:
    manifests.mkdir(parents=True, exist_ok=True)
    path = manifests / "catalog.jsonl"
    torn = path.is_file() and path.stat().st_size and not path.read_bytes().endswith(b"\n")
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(("\n" if torn else "")
                     + json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")


def _commit(part: Path, root: Path, manifests: Path, resource: Resource, acquired: datetime,
            method: str) -> dict:
    """Verify ``part`` and move it into the archive without replacing anything."""
    md5, sha, size = digests(part)
    expected = resource.publisher_md5
    if expected and md5 != expected.lower():
        raise ArchiveError(f"checksum mismatch: publisher {expected}, file {md5}")
    if resource.published_size and size != resource.published_size and not expected:
        raise ArchiveError(f"size mismatch: publisher {resource.published_size}, file {size}")
    existing = find(root, resource.resource_id, md5)
    if existing:
        if digests(existing)[0] != md5:
            raise ArchiveError(f"existing snapshot is damaged and was kept: {existing}")
        if not manifest_path(existing).exists():
            _record(existing, manifests, resource, acquired, REBUILT)
        part.unlink()
        return {**read_manifest(existing), "reused": True, "path": str(existing)}
    final = root / resource.resource_id / f"{acquired:%Y%m%d}_{md5}.{resource.extension}"
    if final.exists():
        raise ArchiveError(f"refusing to overwrite {final}")
    os.rename(part, final)  # on Windows this fails rather than replacing
    entry = _record(final, manifests, resource, acquired, method)
    return {**entry, "reused": False, "path": str(final)}


def _record(snapshot: Path, manifests: Path, resource: Resource, acquired: datetime,
            method: str) -> dict:
    """Write the manifest and catalogue line of a snapshot whose checksum was verified."""
    md5, sha, size = digests(snapshot)
    expected = resource.publisher_md5
    entry = {
        "dataset_id": resource.dataset_id, "resource_id": resource.resource_id,
        "name": resource.name, "source_url": resource.url, "licence": resource.licence,
        "request_form": resource.form,
        "acquired_at": acquired.isoformat(timespec="seconds"), "acquisition": method,
        "published_modified": resource.published_modified,
        "publisher_md5": expected, "md5": md5, "sha256": sha, "size_bytes": size,
        "dataset_version": f"{resource.published_modified or 'unknown'}/{md5}",
        "verification": VERIFIED if expected else UNVERIFIED,
        "coverage": coverage(snapshot) if resource.extension == "csv" else None,
    }
    write_new_json(manifest_path(snapshot), entry, sort_keys=True)
    _append_catalog(manifests, {**entry, "path": str(snapshot)})
    return entry


def manifest_path(snapshot: Path) -> Path:
    return snapshot.with_name(snapshot.name + ".manifest.json")


def read_manifest(snapshot: Path) -> dict:
    try:
        entry = json.loads(manifest_path(snapshot).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ArchiveError(f"manifest missing or unreadable: {snapshot}") from error
    if not isinstance(entry, dict):
        raise ArchiveError(f"manifest missing or unreadable: {snapshot}")
    return entry


def acquire(fetcher, resource: Resource, root: Path, manifests: Path,
            now: datetime | None = None, min_free: int = MIN_FREE_BYTES,
            max_bytes: int = MAX_BYTES) -> dict:
    """Download one resource unless an identical verified snapshot already exists."""
    _validate(resource)
    now = now or datetime.now(timezone.utc)
    if resource.publisher_md5:
        existing = find(root, resource.resource_id, resource.publisher_md5.lower())
        if existing:
            if digests(existing)[0] != resource.publisher_md5.lower():
                raise ArchiveError(f"existing snapshot is damaged and was kept: {existing}")
            if not manifest_path(existing).exists():
                _record(existing, manifests, resource, now, REBUILT)
            return {**read_manifest(existing), "reused": True, "path": str(existing)}
    folder = root / resource.resource_id
    folder.mkdir(parents=True, exist_ok=True)
    if _free_bytes(folder) - (resource.published_size or 0) < min_free:
        raise ArchiveError("not enough free disk space for this download")
    # The partial file is tied to the version, so a new version never resumes an old one.
    version = re.sub(r"[^A-Za-z0-9]", "", resource.publisher_md5
                     or resource.published_modified or "unversioned")[:40]
    part = folder / f"{version}.part"
    if not (resource.publisher_md5 or resource.published_modified):
        part.unlink(missing_ok=True)  # the version is unknown: resuming could mix two
    complete = bool(resource.publisher_md5 and part.is_file()
                    and digests(part)[0] == resource.publisher_md5.lower())
    try:
        if not complete:  # a finished download that was never committed isn't repeated
            fetcher.download(resource.url, part, max_bytes, resource.form)
    except OSError as error:  # disk full, file locked; the partial file is kept
        raise ArchiveError(
            f"download could not be written: {error.strerror or error}") from error
    try:
        return _commit(part, root, manifests, resource, now, "automated download")
    except ArchiveError:
        if part.exists():
            os.replace(part, part.with_name(f"{part.stem}.{now:%Y%m%dT%H%M%S}.rejected"))
        raise


def import_file(source: Path, resource: Resource, root: Path, manifests: Path,
                now: datetime | None = None) -> dict:
    """Register a manually downloaded file. The source file is copied, never moved."""
    _validate(resource)
    now = now or datetime.now(timezone.utc)
    folder = root / resource.resource_id
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / "import.part"
    if part.exists():
        raise ArchiveError(f"an unfinished import exists: {part}")
    shutil.copyfile(source, part)
    try:
        return _commit(part, root, manifests, resource, now, "manual download")
    finally:
        part.unlink(missing_ok=True)


def verify(root: Path) -> list[dict]:
    """Recompute checksums of every archived snapshot.

    Also reports a snapshot without a manifest and a manifest that can't be read.
    """
    snapshots = set()
    for path in root.glob("*/*"):
        if path.name.endswith(".manifest.json"):
            snapshots.add(path.with_name(path.name[: -len(".manifest.json")]))
        elif path.is_file() and path.suffix not in NOT_SNAPSHOTS:
            snapshots.add(path)
    results = []
    for snapshot in sorted(snapshots):
        result = {"path": str(snapshot), "ok": False}
        try:
            expected = read_manifest(snapshot)["sha256"]
            result["ok"] = snapshot.is_file() and digests(snapshot)[1] == expected
        except (ArchiveError, KeyError):
            result["problem"] = ("manifest unreadable" if manifest_path(snapshot).exists()
                                 else "manifest missing")
        results.append(result)
    return results


def retention_report(root: Path, pinned_md5s: set[str], keep_newest: int = 4) -> list[dict]:
    """Classify snapshots under the proposed policy. Deletes nothing."""
    report = []
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        entries = [(m, json.loads(m.read_text(encoding="utf-8")))
                   for m in folder.glob("*.manifest.json")]
        entries.sort(key=lambda item: item[1]["acquired_at"], reverse=True)
        for index, (_, entry) in enumerate(entries):
            reason = ("pinned" if entry["md5"] in pinned_md5s
                      else "newest" if index < keep_newest else None)
            report.append({"resource_id": folder.name, "md5": entry["md5"],
                           "protected": reason is not None, "reason": reason})
    return report
