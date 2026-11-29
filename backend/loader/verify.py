"""Compare a loaded publication with its verified payload files. Reads only."""

import hashlib
import io
from datetime import date, datetime, timezone
from decimal import Decimal

import pandas as pd

from . import source
from .catalog import read_only, rows
from .errors import LoaderError

# Natural key per payload table that is compared row by row.
KEYS = {
    "stations": ("id",), "station_aliases": ("source_key",), "areas": ("id",),
    "source_snapshots": ("resource_id", "md5"), "model_versions": ("id",),
    "station_model_evaluations": ("station_id", "model_version_id"),
    "issued_outlooks": ("station_id",), "issued_warnings": ("station_id",)}
PER_PUBLICATION = ("station_model_evaluations", "issued_outlooks", "issued_warnings")
# Assigned or recomputed by the loader (see database.py).
ASSIGNED = {"issued_warnings": ("is_new_watch",)}
# Set when a row is first stored and kept by later publications: the database may
# hold an earlier time than a later payload states.
FIRST_STORED = {"source_snapshots": ("validated_at",), "model_versions": ("created_at",)}


def _same(stored, expected) -> bool:
    if stored is None or expected is None:
        return stored is None and expected is None
    if isinstance(stored, bool) or isinstance(expected, bool):
        return stored == expected
    if isinstance(stored, datetime):
        moment = datetime.fromisoformat(expected)
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return stored == moment
    if isinstance(stored, date):
        return stored.isoformat() == expected
    if isinstance(stored, Decimal):
        wanted = Decimal(str(expected))
        return stored == wanted.quantize(stored)
    return stored == expected


def _table(link, name: str, expected: list, publication_id: int) -> dict:
    keys = KEYS[name]
    query = f"SELECT * FROM public.{name}"
    stored = (rows(link, query + " WHERE publication_id = %s", publication_id)
              if name in PER_PUBLICATION else rows(link, query))
    held = {tuple(r[k] for k in keys): r for r in stored}
    missing, differing, kept = 0, {}, {}
    for row in expected:
        found = held.get(tuple(row.get(k) for k in keys))
        if found is None:
            missing += 1
            continue
        for column, value in row.items():
            # publication_id is the database's own in the per-publication tables.
            if column == "publication_id" or column in ASSIGNED.get(name, ()):
                continue
            held_value = found.get(column)
            if not _same(held_value, value):
                earlier = (column in FIRST_STORED.get(name, ()) and held_value is not None
                           and held_value < datetime.fromisoformat(value))
                tally = kept if earlier else differing
                tally[column] = tally.get(column, 0) + 1
    return {"payload_rows": len(expected), "database_rows": len(stored), "missing": missing,
            "extra": len(stored) - (len(expected) - missing), "differing_columns": differing,
            "kept_from_earlier_publication": kept}


class _Digest:
    """Per-station row counts and a hash over canonical lines in a fixed order."""

    def __init__(self):
        self.total, self.stations = hashlib.sha256(), {}

    def add(self, station: str, line: str):
        entry = self.stations.get(station)
        if entry is None:
            entry = self.stations[station] = [0, hashlib.sha256()]
        data = f"{station}|{line}\n".encode("utf-8")
        entry[0] += 1
        entry[1].update(data)
        self.total.update(data)

    def result(self) -> dict:
        return {station: (n, h.hexdigest()) for station, (n, h) in self.stations.items()}


def _metres(value) -> str:
    return f"{Decimal(str(value)):.3f}"


def _content(link, name: str, data: bytes) -> dict:
    frame = pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False)
    expected, stored = _Digest(), _Digest()
    if name == "readings":
        moments = pd.to_datetime(frame["measured_at"], utc=True, format="ISO8601")
        frame = frame.assign(epoch=(moments - pd.Timestamp("1970-01-01", tz="UTC"))
                             // pd.Timedelta(seconds=1))
        frame = frame.sort_values(["station_id", "epoch"], kind="stable")
        for r in frame.itertuples(index=False):
            expected.add(r.station_id, f"{r.epoch}|{_metres(r.depth_m)}|{r.quality_flag}|"
                                       f"{r.resource_id}|{r.md5}")
        query = """SELECT r.station_id, extract(epoch FROM r.measured_at)::bigint,
              r.depth_m::text, r.quality_flag, s.resource_id, s.md5
            FROM public.readings r JOIN public.source_snapshots s ON s.id = r.snapshot_id
            ORDER BY r.station_id COLLATE "C", r.measured_at"""
    else:
        frame = frame.sort_values(["station_id", "day"], kind="stable")
        for r in frame.itertuples(index=False):
            expected.add(r.station_id, f"{r.day}|{_metres(r.median_depth_m)}|"
                                       f"{int(r.n_readings)}|{int(r.n_flagged)}")
        query = """SELECT station_id, day::text, median_depth_m::text, n_readings, n_flagged
            FROM public.daily_levels ORDER BY station_id COLLATE "C", day"""
    with link.cursor() as cursor:
        for record in cursor.stream(query):
            stored.add(record[0], "|".join(str(v) for v in record[1:]))
    wanted, got = expected.result(), stored.result()
    differing = sorted(s for s in wanted.keys() | got.keys() if wanted.get(s) != got.get(s))
    return {
        "payload_rows": len(frame), "database_rows": sum(n for n, _ in got.values()),
        "payload_stations": len(wanted), "database_stations": len(got),
        "stations_differing": len(differing), "first_differing_stations": differing[:10],
        "payload_sha256": expected.total.hexdigest(),
        "database_sha256": stored.total.hexdigest()}


def verify(link, store, local_publication: int | None = None) -> dict:
    """``matches`` is true only when the database holds exactly the payload."""
    data = source.read(store, local_publication)
    mark = data.manifest["processing_fingerprint"]
    with read_only(link):
        found = rows(link, """SELECT id, published_at, is_current FROM public.publications
            WHERE processing_fingerprint = %s""", mark)
        if not found:
            raise LoaderError("the database holds no publication with this fingerprint")
        identifier = found[0]["id"]
        tables = {name: _table(link, name, data.tables[name], identifier) for name in KEYS}
        content = {name: _content(link, name, data.csv[name])
                   for name in ("readings", "daily_levels")}
        checks = rows(link, """SELECT
            (SELECT count(*) FROM public.publications WHERE is_current) AS current_publications,
            (SELECT count(*) FROM public.issued_outlooks WHERE available) AS available_outlooks,
            (SELECT count(*) FROM public.issued_warnings w JOIN public.issued_outlooks o
               ON o.id = w.outlook_id AND o.station_id = w.station_id
               AND o.publication_id = w.publication_id
               WHERE w.publication_id = %(id)s) AS warnings_linked_to_own_outlook,
            (SELECT count(*) FROM public.publication_snapshots
               WHERE publication_id = %(id)s) AS publication_snapshots,
            (SELECT count(*) FROM public.publication_models
               WHERE publication_id = %(id)s) AS publication_models,
            (SELECT count(*) FROM public.model_version_snapshots) AS model_version_snapshots,
            (SELECT count(*) FROM public.ingestion_runs WHERE status = 'running') AS running_runs
            """.replace("%(id)s", str(int(identifier))))[0]
        statuses = {r["status"]: r["n"] for r in rows(link, """SELECT status, count(*) AS n
            FROM public.issued_warnings WHERE publication_id = %s GROUP BY 1 ORDER BY 1""",
                                                      identifier)}
    expected = {name: len(data.tables[name]) for name in
                ("publication_snapshots", "publication_models", "model_version_snapshots")}
    problems = []
    for name, item in tables.items():
        if item["missing"] or item["differing_columns"] or item["extra"]:
            problems.append(name)
    for name, item in content.items():
        if item["payload_sha256"] != item["database_sha256"]:
            problems.append(name)
    if (checks["current_publications"] != 1 or checks["available_outlooks"]
            or checks["running_runs"]
            or checks["warnings_linked_to_own_outlook"] != len(data.tables["issued_warnings"])
            or any(checks[name] != n for name, n in expected.items())):
        problems.append("integrity")
    return {
        "database_publication": {**found[0]}, "local_publication": data.manifest["publication_id"],
        "processing_fingerprint": mark, "matches": not problems, "problems": problems,
        "tables": tables, "content": content, "integrity": checks, "status_counts": statuses}
