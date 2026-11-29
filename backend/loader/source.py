"""Read one committed local publication, verifying every byte that will be loaded."""

import hashlib
import io
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ..pipeline import checks, payload
from ..pipeline.store import CSV_TABLES, Store
from .errors import LoaderError

JSON_TABLES = (
    "stations", "station_aliases", "areas", "source_snapshots", "run_snapshots",
    "publication_snapshots", "publications", "model_versions", "model_version_snapshots",
    "publication_models", "station_model_evaluations", "issued_outlooks", "issued_warnings")
CSV_HEADERS = {
    "readings": ["station_id", "measured_at", "depth_m", "quality_flag", "resource_id", "md5"],
    "daily_levels": ["station_id", "day", "median_depth_m", "n_readings", "n_flagged"]}


@dataclass
class Payload:
    manifest: dict
    tables: dict        # JSON tables as lists of rows
    csv: dict           # verified bytes of the CSV tables
    labels: dict        # resource id -> label, from the store's refresh status
    producer_run: dict  # the producer's run record, if it is still logged

    @property
    def publication(self) -> dict:
        return self.tables["publications"][0]


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(root: Path, publication_id: int | None = None) -> Payload:
    store = Store(root)
    entry = store.current() if publication_id is None else store.entry(publication_id)
    if entry is None:
        raise LoaderError("the local store holds no publication")
    folder = store.folder(entry)
    sums = (folder / "SHA256SUMS").read_bytes()
    if _digest(sums) != entry["sums_sha256"]:
        raise LoaderError("checksum mismatch: SHA256SUMS differs from the store index")
    files = {}
    for line in sums.decode("utf-8").splitlines():
        expected, name = line.split("  ", 1)
        data = (folder / name).read_bytes()
        if _digest(data) != expected:
            raise LoaderError(f"checksum mismatch: {name}")
        files[name] = data

    def listed(name: str) -> bytes:
        if name not in files:
            raise LoaderError(f"{name} is not covered by SHA256SUMS")
        return files[name]

    manifest = json.loads(listed("manifest.json"))
    if manifest["payload_schema"] != payload.SCHEMA_VERSION:
        raise LoaderError(f"unsupported payload schema {manifest['payload_schema']}")
    tables = {name: json.loads(listed(f"tables/{name}.json")) for name in JSON_TABLES}
    csv = {name: listed(f"tables/{name}.csv") for name in CSV_TABLES}
    frames = {}
    for name, data in csv.items():
        frame = pd.read_csv(io.BytesIO(data))
        if list(frame.columns) != CSV_HEADERS[name]:
            raise LoaderError(f"unexpected columns in {name}.csv")
        frames[name] = frame
    counts = checks.check({**tables, **frames})
    if counts != manifest["row_counts"]:
        raise LoaderError("row counts differ from the manifest")
    if any(o["available"] for o in tables["issued_outlooks"]):
        raise LoaderError("the payload holds an available outlook; only measured-only "
                          "publications are accepted")
    marks = {manifest["processing_fingerprint"], entry["processing_fingerprint"],
             tables["publications"][0]["processing_fingerprint"]}
    if len(marks) != 1:
        raise LoaderError("the processing fingerprint is inconsistent")
    # The portal states no time zone for its modification time; UTC is assumed (TRD 15.3).
    for row in tables["source_snapshots"]:
        modified = row["source_last_modified"]
        if modified and datetime.fromisoformat(modified).tzinfo is None:
            row["source_last_modified"] = datetime.fromisoformat(modified).replace(
                tzinfo=timezone.utc).isoformat()
    labels = {key: row.get("resource_label") for key, row in store.refresh_status().items()}
    return Payload(manifest, tables, csv, labels, store.runs().get(manifest["run_id"], {}))
