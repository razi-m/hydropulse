"""Local publication store with the semantics the database must later provide.

    <root>/index.json            committed publications and the current one (commit point)
    <root>/runs.jsonl            run records; the last line of a run id is its state
    <root>/refresh_status.json   freshness facts, updated by every run
    <root>/publications/NNNNNN/  immutable payload with SHA256SUMS
    <root>/lock                  non-blocking run lock

A publication exists only once ``index.json`` names it, so a crash can't leave a
partial one visible. Nothing committed is ever modified or deleted.
"""

import contextlib
import hashlib
import json
import os
import time
from pathlib import Path

import pandas as pd

CSV_TABLES = ("readings", "daily_levels")
FINISHED = ("succeeded", "skipped_unchanged", "failed", "quality_gate_failed", "abandoned")


REPLACE_ATTEMPTS = 50


class LockHeld(RuntimeError):
    """Another run is active."""


class StoreError(RuntimeError):
    """The store can't do what was asked."""


def _json(value) -> str:
    return json.dumps(value, indent=1, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n"


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise StoreError(f"{path.name} is unreadable; it was left unchanged") from error


def _replace(path: Path, text: str) -> None:
    """Atomic write: readers see the old content or the new content."""
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    for attempt in range(REPLACE_ATTEMPTS):
        try:
            os.replace(temporary, path)
            return
        except PermissionError:  # Windows: a reader has the file open for a moment
            if attempt + 1 == REPLACE_ATTEMPTS:
                raise
            time.sleep(0.1)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)

    @contextlib.contextmanager
    def lock(self):
        """Held for the whole run. The operating system releases it if the process dies."""
        self.root.mkdir(parents=True, exist_ok=True)
        handle = open(self.root / "lock", "a+b")
        try:
            try:
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise LockHeld("another run active") from None
            yield
        finally:
            handle.close()

    # -- reading ------------------------------------------------------------
    def index(self) -> dict:
        path = self.root / "index.json"
        if not path.is_file():
            return {"current": None, "publications": []}
        index = _read_json(path)
        if not isinstance(index, dict) or not {"current", "publications"} <= index.keys():
            raise StoreError("index.json is unreadable; it was left unchanged")
        return index

    def entry(self, publication_id: int) -> dict:
        for item in self.index()["publications"]:
            if item["publication_id"] == publication_id:
                return item
        raise StoreError(f"no publication {publication_id}")

    def current(self) -> dict | None:
        index = self.index()
        return None if index["current"] is None else self.entry(index["current"])

    def folder(self, entry: dict) -> Path:
        return self.root / "publications" / entry["folder"]

    def read(self, entry: dict, table: str):
        folder = self.folder(entry)
        if table in CSV_TABLES:
            return pd.read_csv(folder / "tables" / f"{table}.csv")
        name = "manifest.json" if table == "manifest" else f"tables/{table}.json"
        return json.loads((folder / name).read_text(encoding="utf-8"))

    def verify(self) -> list[dict]:
        results = []
        for entry in self.index()["publications"]:
            folder = self.folder(entry)
            sums = folder / "SHA256SUMS"
            ok = sums.is_file() and sha256(sums) == entry["sums_sha256"]
            if ok:
                for line in sums.read_text(encoding="utf-8").splitlines():
                    expected, name = line.split("  ", 1)
                    ok = ok and (folder / name).is_file() and sha256(folder / name) == expected
            results.append({"publication_id": entry["publication_id"], "ok": bool(ok)})
        return results

    # -- runs ---------------------------------------------------------------
    def runs(self) -> dict:
        path = self.root / "runs.jsonl"
        latest: dict = {}
        if path.is_file():
            for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
                try:
                    record = json.loads(line)
                    latest[record["run_id"]] = record
                except (ValueError, KeyError, TypeError):
                    continue  # a line cut off by a crash, or damaged
        return latest

    def record_run(self, record: dict) -> None:
        path = self.root / "runs.jsonl"
        torn = path.is_file() and path.stat().st_size and not path.read_bytes().endswith(b"\n")
        with open(path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(("\n" if torn else "")
                         + json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")

    def next_run_id(self) -> int:
        # published run ids count too, so a lost run log can't hand one out twice
        published = [e["run_id"] for e in self.index()["publications"]]
        return max([*self.runs(), *published], default=0) + 1

    def recover(self, now: str) -> list[dict]:
        """Resolve runs left ``running``; call only while holding the lock (TRD 4 step 10)."""
        published = {e["run_id"] for e in self.index()["publications"]}
        resolved = []
        for run_id, record in self.runs().items():
            if record["status"] != "running":
                continue
            done = run_id in published
            record = {**record, "status": "succeeded" if done else "abandoned",
                      "finished_at": now,
                      "note": "recovered after crash" if done else "abandoned after crash"}
            self.record_run(record)
            resolved.append(record)
        return resolved

    # -- writing ------------------------------------------------------------
    def commit(self, tables: dict, manifest: dict) -> dict:
        """Write the payload, then name it in the index as the current publication."""
        index = self.index()
        fingerprint = manifest["processing_fingerprint"]
        if any(e["processing_fingerprint"] == fingerprint for e in index["publications"]):
            raise StoreError("this input and configuration is already published")
        publication_id = max((e["publication_id"] for e in index["publications"]), default=0) + 1
        folder = f"{publication_id:06d}_run{manifest['run_id']}"
        final = self.root / "publications" / folder
        working = final.with_name(".building-" + folder)
        (working / "tables").mkdir(parents=True, exist_ok=False)
        for name, rows in tables.items():
            if name in CSV_TABLES:
                rows.to_csv(working / "tables" / f"{name}.csv", index=False,
                            lineterminator="\n", encoding="utf-8")
            else:
                _replace(working / "tables" / f"{name}.json", _json(rows))
        _replace(working / "manifest.json", _json({**manifest, "publication_id": publication_id}))
        files = sorted(p for p in working.rglob("*") if p.is_file())
        _replace(working / "SHA256SUMS", "".join(
            f"{sha256(p)}  {p.relative_to(working).as_posix()}\n" for p in files))
        os.rename(working, final)
        entry = {"publication_id": publication_id, "folder": folder, "kind": "normal",
                 "run_id": manifest["run_id"], "processing_fingerprint": fingerprint,
                 "published_at": manifest["published_at"], "note": None,
                 "sums_sha256": sha256(final / "SHA256SUMS")}
        index["publications"].append(entry)
        index["current"] = publication_id
        _replace(self.root / "index.json", _json(index))
        return entry

    def rollback(self, publication_id: int, note: str) -> dict:
        """Make an earlier publication current again. No alert, no new publication."""
        if not note.strip():
            raise StoreError("a rollback needs a note")
        index = self.index()
        if publication_id == index["current"]:
            raise StoreError("that publication is already current")
        entry = self.entry(publication_id)
        if not all(r["ok"] for r in self.verify() if r["publication_id"] == publication_id):
            raise StoreError("that publication fails its checksum verification")
        for item in index["publications"]:
            if item["publication_id"] == publication_id:
                item["note"] = note.strip()
                entry = item
        index["current"] = publication_id
        _replace(self.root / "index.json", _json(index))
        return entry

    def refresh_status(self) -> dict:
        path = self.root / "refresh_status.json"
        return _read_json(path) if path.is_file() else {}

    def write_refresh_status(self, rows: dict) -> None:
        _replace(self.root / "refresh_status.json", _json(rows))
