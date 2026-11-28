"""Choose the groundwater input files from what is already held. No network access.

For each resource of the dataset, saved portal metadata is searched newest first
for a version that is held locally, as an archived snapshot or as a read-only
original. The chosen file is checksum-verified on every run.
"""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import archive, ckan


class SourceError(RuntimeError):
    """No verified input is available."""


@dataclass(frozen=True)
class Source:
    resource_id: str
    name: str
    path: Path
    md5: str
    size_bytes: int
    source_url: str
    source_last_modified: str | None
    fetched_at: str
    held_as: str  # "archived snapshot" or "original dataset"
    newer_published: bool

    def key(self) -> dict:
        return {"resource_id": self.resource_id, "md5": self.md5}


def saved_metadata(manifests: Path, dataset: str) -> list[dict]:
    """Saved portal metadata of one dataset, newest first."""
    files = sorted((manifests / "metadata").glob(f"{dataset}_*.json"), reverse=True)
    return [json.loads(f.read_text(encoding="utf-8")) for f in files]


def originals_by_md5(raw: Path) -> dict:
    """``{md5: path}`` of the original CSVs, which are only opened for reading."""
    if not raw.is_dir():
        return {}
    return {archive.digests(p)[0]: p for p in sorted(raw.glob("*.csv")) if p.is_file()}


def resolve(dirs, dataset: str) -> list[Source]:
    history = saved_metadata(dirs.manifests, dataset)
    if not history:
        raise SourceError(f"no saved metadata for {dataset}; run "
                          "'python -m backend.pipeline.collect metadata groundwater'")
    versions: dict[str, list] = {}
    for result in history:
        for resource in ckan.resources(result):
            versions.setdefault(resource.resource_id, []).append(resource)
    originals = originals_by_md5(dirs.raw)
    sources = []
    for resource_id, listed in versions.items():
        source = held(dirs, originals, resource_id, listed)
        if source is None:
            raise SourceError(f"no held version of resource {resource_id}; collect it first")
        sources.append(source)
    return sorted(sources, key=lambda s: (s.name, s.resource_id))


def held(dirs, originals: dict, resource_id: str, listed: list) -> Source | None:
    latest = (listed[0].publisher_md5 or "").lower()
    for resource in listed:
        md5 = (resource.publisher_md5 or "").lower()
        if not md5:
            continue
        snapshot = archive.find(dirs.download, resource_id, md5)
        if snapshot is not None:
            if archive.digests(snapshot)[0] != md5:
                raise SourceError(f"snapshot is damaged: {snapshot.name}")
            entry = archive.read_manifest(snapshot)
            return Source(resource_id, resource.name, snapshot, md5, entry["size_bytes"],
                          resource.url, resource.published_modified, entry["acquired_at"],
                          "archived snapshot", md5 != latest)
        original = originals.get(md5)
        if original is not None:
            info = original.stat()
            fetched = datetime.fromtimestamp(info.st_mtime, timezone.utc)
            return Source(resource_id, resource.name, original, md5, info.st_size,
                          resource.url, resource.published_modified,
                          fetched.isoformat(timespec="seconds"), "original dataset",
                          md5 != latest)
    return None
