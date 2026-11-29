"""Publish a verified payload (TRD section 4, Schema sections 3 and 7).

A session advisory lock covers the whole run. The run row is committed first, so
a crash leaves evidence. Everything else, including the run's final status and
the freshness facts, commits in one transaction.
"""

import contextlib
from datetime import datetime
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from ..pipeline import payload as producer
from ..pipeline.store import LockHeld
from . import source
from .errors import LoaderError, safe_message
from .measurements import load_measurements

DONE, FAILED, GATE, BUSY = 0, 1, 2, 3
LOCK_NAME = "hydropulse_pipeline"
STATION_FIXED = ("id", "source_key", "source_latitude", "source_longitude",
                 "first_measured_at", "last_measured_at")


@contextlib.contextmanager
def lock(link: psycopg.Connection):
    """Non-blocking; the server releases it if the connection dies."""
    got = link.execute("SELECT pg_try_advisory_lock(hashtext(%s))", [LOCK_NAME]).fetchone()[0]
    if not got:
        raise LockHeld("another run active")
    try:
        yield
    finally:
        if not link.closed:
            link.execute("SELECT pg_advisory_unlock(hashtext(%s))", [LOCK_NAME])


def recover(link) -> list[int]:
    """Resolve runs left ``running``; call only while holding the lock."""
    with link.transaction():
        rows = link.execute(
            """UPDATE ingestion_runs r SET finished_at = clock_timestamp(),
                 status = CASE WHEN EXISTS (SELECT 1 FROM publications p WHERE p.run_id = r.id)
                               THEN 'succeeded' ELSE 'abandoned' END,
                 note = CASE WHEN EXISTS (SELECT 1 FROM publications p WHERE p.run_id = r.id)
                             THEN 'recovered after crash' ELSE 'abandoned after crash' END
               WHERE status = 'running' RETURNING id""").fetchall()
    return sorted(r[0] for r in rows)


def insert_rows(link, table: str, rows: list[dict], suffix: str = "",
                returning: str | None = None) -> list:
    """Insert JSON rows. Every field must be a column of the table."""
    if not rows:
        return []
    columns = list(rows[0])
    if any(set(r) != set(columns) for r in rows):
        raise LoaderError(f"{table}: rows have differing fields")
    known = {r[0] for r in link.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = %s", [table])}
    unknown = sorted(set(columns) - known)
    if unknown:
        raise LoaderError(f"{table}: the database has no column {', '.join(unknown)}")
    names = sql.SQL(", ").join(map(sql.Identifier, columns))
    query = sql.SQL("INSERT INTO {t} AS cur ({c}) SELECT {c} FROM "
                    "jsonb_populate_recordset(NULL::{t}, %s) ").format(
        t=sql.Identifier(table), c=names) + sql.SQL(suffix)
    if returning:
        query += sql.SQL(" RETURNING " + returning)
    cursor = link.execute(query, [Jsonb(rows)])
    return cursor.fetchall() if returning else []


# -- reference rows ------------------------------------------------------------
def _stations(link, tables: dict) -> None:
    rows = tables["stations"]
    # A reviewed position (cited, plausible or confirmed) is never replaced by an
    # uncited one. Source identity is immutable in the database.
    keep = ("excluded.coord_source IS NULL AND (cur.coord_source IS NOT NULL "
            "OR cur.coord_status IN ('plausible','confirmed'))")
    columns = [c for c in rows[0] if c not in STATION_FIXED]
    values = []
    for column in columns:
        incoming = f"excluded.{column}"
        if column in ("display_latitude", "display_longitude"):
            # An uncited display position must equal the stored source position.
            stored = column.replace("display", "source")
            incoming = (f"CASE WHEN excluded.coord_source IS NULL THEN cur.{stored} "
                        f"ELSE excluded.{column} END")
        if column.startswith(("display_latitude", "display_longitude", "coord_")):
            incoming = f"CASE WHEN {keep} THEN cur.{column} ELSE {incoming} END"
        values.append(incoming)
    new = f"ROW({', '.join(values)})"
    suffix = (f"ON CONFLICT (id) DO UPDATE SET ({', '.join(columns)}) = {new} "
              f"WHERE ROW({', '.join('cur.' + c for c in columns)}) IS DISTINCT FROM {new}")
    insert_rows(link, "stations", rows, suffix)
    mismatched = link.execute(
        """SELECT count(*) FROM stations s JOIN jsonb_to_recordset(%s)
             AS i(id text, source_key text) USING (id)
           WHERE s.source_key <> i.source_key""", [Jsonb(rows)]).fetchone()[0]
    if mismatched:
        raise LoaderError("a station id is stored with a different source key")
    insert_rows(link, "station_aliases", tables["station_aliases"],
                "ON CONFLICT (source_key) DO NOTHING")
    insert_rows(link, "areas", tables["areas"],
                "ON CONFLICT (id) DO UPDATE SET name = excluded.name "
                "WHERE cur.name IS DISTINCT FROM excluded.name")


def _snapshot_ids(link) -> dict:
    return {(r, m): i for i, r, m in link.execute(
        "SELECT id, resource_id, md5 FROM source_snapshots")}


def _snapshots(link, tables: dict) -> dict:
    """Insert or reuse snapshots; return ``{(resource_id, md5): id}``."""
    insert_rows(link, "source_snapshots", tables["source_snapshots"], """
        ON CONFLICT (resource_id, md5) DO UPDATE SET
          local_path = excluded.local_path,
          latest_measured_at = coalesce(cur.latest_measured_at, excluded.latest_measured_at),
          validated_at = coalesce(cur.validated_at, excluded.validated_at),
          validation_status = CASE WHEN cur.validation_status = 'pending'
                              THEN excluded.validation_status ELSE cur.validation_status END""")
    invalid = {(r, m) for r, m in link.execute(
        "SELECT resource_id, md5 FROM source_snapshots WHERE validation_status = 'invalid'")}
    if any((r["resource_id"], r["md5"]) in invalid for r in tables["publication_snapshots"]):
        raise LoaderError("an input snapshot is marked invalid in the database")
    return _snapshot_ids(link)


def _link_run(link, run_id: int, rows: list, ids: dict) -> None:
    insert_rows(link, "run_snapshots",
                [{"run_id": run_id, "snapshot_id": ids[(r["resource_id"], r["md5"])],
                  "role": r["role"]} for r in rows if (r["resource_id"], r["md5"]) in ids],
                "ON CONFLICT DO NOTHING")


# -- publication ---------------------------------------------------------------
def _publication(link, tables: dict, run_id: int, ids: dict) -> tuple[int, dict]:
    """The publication row, its results and the exactly-one-current switch."""
    previous = {r[0]: {"status": r[1], "severity_band": r[2]} for r in link.execute(
        """SELECT w.station_id, w.status, w.severity_band FROM issued_warnings w
           JOIN publications p ON p.id = w.publication_id AND p.is_current""")}
    link.execute("UPDATE publications SET is_current = false WHERE is_current")
    header = {**tables["publications"][0], "run_id": run_id, "is_current": True}
    publication_id = insert_rows(link, "publications", [header], returning="id")[0][0]

    def linked(rows):
        return [{**r, "publication_id": publication_id} for r in rows]

    insert_rows(link, "publication_snapshots", linked(
        [{"snapshot_id": ids[(r["resource_id"], r["md5"])]}
         for r in tables["publication_snapshots"]]))
    insert_rows(link, "model_versions", tables["model_versions"],
                "ON CONFLICT (id) DO NOTHING")
    insert_rows(link, "model_version_snapshots", [
        {"model_version_id": r["model_version_id"],
         "snapshot_id": ids[(r["resource_id"], r["md5"])]}
        for r in tables["model_version_snapshots"]], "ON CONFLICT DO NOTHING")
    for name in ("publication_models", "station_model_evaluations"):
        insert_rows(link, name, linked(tables[name]))
    outlooks = dict(insert_rows(link, "issued_outlooks", linked(tables["issued_outlooks"]),
                                returning="station_id, id"))
    # "New" is relative to the publication that was current in this database.
    warnings = [{**w, "publication_id": publication_id,
                 "outlook_id": outlooks[w["station_id"]],
                 "is_new_watch": producer.is_new_watch(w, previous.get(w["station_id"]))}
                for w in tables["issued_warnings"]]
    changed = sum(new["is_new_watch"] != old["is_new_watch"]
                  for new, old in zip(warnings, tables["issued_warnings"]))
    insert_rows(link, "issued_warnings", warnings)
    return publication_id, {"is_new_watch_differing_from_payload": changed}


def _gates(link, data: source.Payload) -> dict:
    """Refuse a payload older than what the database already published."""
    newest = link.execute(
        """SELECT p.published_at, max(s.latest_measured_at) FROM publications p
           JOIN publication_snapshots l ON l.publication_id = p.id
           JOIN source_snapshots s ON s.id = l.snapshot_id
           GROUP BY p.id ORDER BY p.published_at DESC, p.id DESC LIMIT 1""").fetchone()
    if newest is None:
        return {}
    inputs = {(r["resource_id"], r["md5"]) for r in data.tables["publication_snapshots"]}
    latest = max(datetime.fromisoformat(s["latest_measured_at"])
                 for s in data.tables["source_snapshots"]
                 if (s["resource_id"], s["md5"]) in inputs)
    published = datetime.fromisoformat(data.publication["published_at"])
    return {
        "database_publication_not_newer": {
            "value": published.isoformat(), "limit": newest[0].isoformat(),
            "passed": published >= newest[0]},
        "database_latest_measurement_not_backwards": {
            "value": latest.isoformat(), "limit": newest[1] and newest[1].isoformat(),
            "passed": newest[1] is None or latest >= newest[1]}}


# -- run bookkeeping -----------------------------------------------------------
def _refresh(link, status: str, data: source.Payload | None, published: bool) -> None:
    """TRD section 4 step 8. Hashes and times only; never error text."""
    now = link.execute("SELECT clock_timestamp()").fetchone()[0]
    success = now if status in ("succeeded", "skipped_unchanged") else None
    if data is None:  # the inputs couldn't be read
        link.execute("""UPDATE public_refresh_status
            SET last_attempt_at = %s, last_attempt_status = %s""", [now, status])
        return
    snapshots = {(s["resource_id"], s["md5"]): s for s in data.tables["source_snapshots"]}
    for item in data.tables["publication_snapshots"]:
        resource, md5 = item["resource_id"], item["md5"]
        # A refused older payload must not make an older file look newly downloaded.
        newest = None if status == "quality_gate_failed" else md5
        link.execute("""INSERT INTO public_refresh_status AS cur (resource_id, resource_label,
              last_attempt_at, last_attempt_status, last_success_at, last_source_change_at,
              latest_downloaded_md5, latest_validated_md5, latest_published_md5,
              latest_measured_at)
            VALUES (%(resource)s, %(label)s, %(now)s, %(status)s, %(success)s,
              %(changed)s, %(newest)s, %(done)s, %(done)s, %(measured)s)
            ON CONFLICT (resource_id) DO UPDATE SET
              resource_label = coalesce(%(known)s, cur.resource_label),
              last_attempt_at = excluded.last_attempt_at,
              last_attempt_status = excluded.last_attempt_status,
              last_success_at = coalesce(excluded.last_success_at, cur.last_success_at),
              last_source_change_at = CASE WHEN excluded.latest_downloaded_md5 IS NULL
                  OR excluded.latest_downloaded_md5 IS NOT DISTINCT FROM cur.latest_downloaded_md5
                  THEN cur.last_source_change_at ELSE excluded.last_source_change_at END,
              latest_downloaded_md5 = coalesce(excluded.latest_downloaded_md5,
                                               cur.latest_downloaded_md5),
              latest_validated_md5 = coalesce(excluded.latest_validated_md5,
                                              cur.latest_validated_md5),
              latest_published_md5 = coalesce(excluded.latest_published_md5,
                                              cur.latest_published_md5),
              latest_measured_at = coalesce(excluded.latest_measured_at,
                                            cur.latest_measured_at)""",
            {"resource": resource, "label": data.labels.get(resource) or resource,
             "known": data.labels.get(resource), "now": now, "status": status,
             "success": success, "changed": now if newest else None, "newest": newest,
             "done": md5 if published else None,
             "measured": snapshots[(resource, md5)]["latest_measured_at"] if published else None})


def _finish(link, record: dict) -> None:
    link.execute("""UPDATE ingestion_runs SET finished_at = clock_timestamp(), status = %s,
        processing_fingerprint = %s, counts = %s, gate_results = %s, note = %s, error = %s
        WHERE id = %s""",
                 [record["status"], record["processing_fingerprint"],
                  None if record["counts"] is None else Jsonb(record["counts"]),
                  None if record["gate_results"] is None else Jsonb(record["gate_results"]),
                  record["note"], record["error"], record["run_id"]])


def _publish(link, data: source.Payload, record: dict, force: bool) -> int:
    """The single publication transaction. Fills ``record``; returns the exit code."""
    tables = data.tables
    with link.transaction():
        done = link.execute("SELECT id FROM publications WHERE processing_fingerprint = %s",
                            [record["processing_fingerprint"]]).fetchone()
        published, code = False, DONE
        gates = {} if done else _gates(link, data)
        if gates:
            record["gate_results"] = {**(record["gate_results"] or {}), **gates}
        if done:
            _link_run(link, record["run_id"], tables["run_snapshots"], _snapshot_ids(link))
            if force:
                record.update(status="succeeded", note="forced: identical fingerprint already "
                              f"published as {done[0]}; checked, not published again")
            else:
                record.update(status="skipped_unchanged", note=f"already published as {done[0]}")
        elif not all(g["passed"] for g in gates.values()):
            record.update(status="quality_gate_failed",
                          note="the payload is older than the database; nothing published")
            code = GATE
        else:
            _stations(link, tables)
            ids = _snapshots(link, tables)
            _link_run(link, record["run_id"], tables["run_snapshots"], ids)
            counts = load_measurements(link, data.csv, tables["stations"])
            publication_id, extra = _publication(link, tables, record["run_id"], ids)
            record.update(status="succeeded", publication_id=publication_id,
                          note=f"published {publication_id}",
                          counts={**(record["counts"] or {}), "load": {**counts, **extra}})
            published = True
        _refresh(link, record["status"], data, published)
        _finish(link, record)
    return code


def load(link, store: Path, local_publication: int | None = None, force: bool = False,
         trigger: str = "manual") -> tuple[int, dict]:
    """Load one local publication. Raises ``LockHeld`` if another run is active."""
    with lock(link):
        recovered = recover(link)
        run_id = link.execute(
            """INSERT INTO ingestion_runs (started_at, trigger, status)
               VALUES (clock_timestamp(), %s, 'running') RETURNING id""",
            [trigger]).fetchone()[0]
        record = {"run_id": run_id, "status": "running", "publication_id": None,
                  "processing_fingerprint": None, "counts": None, "gate_results": None,
                  "note": None, "error": None, "recovered_runs": recovered}
        data = None
        try:
            data = source.read(store, local_publication)
            record.update(
                processing_fingerprint=data.manifest["processing_fingerprint"],
                counts=data.producer_run.get("counts"),
                gate_results=data.producer_run.get("gate_results"))
            return _publish(link, data, record, force), record
        except Exception as error:  # the transaction rolled back; the publication stands
            record.update(status="failed", publication_id=None, note=None,
                          error=safe_message(error, [Path(store).resolve()]))
            if record["counts"]:
                record["counts"] = {k: v for k, v in record["counts"].items() if k != "load"}
            # If the connection is gone, the next run marks this one abandoned.
            with contextlib.suppress(psycopg.OperationalError):
                with link.transaction():
                    _refresh(link, "failed", data, False)
                    _finish(link, record)
            return FAILED, record


def rollback(link, publication_id: int, note: str) -> dict:
    """Make an earlier publication current again (TRD 12.1). Creates nothing."""
    if not note.strip():
        raise LoaderError("a rollback needs a note")
    with lock(link):
        recover(link)
        with link.transaction():
            row = link.execute("SELECT is_current FROM publications WHERE id = %s FOR UPDATE",
                               [publication_id]).fetchone()
            if row is None:
                raise LoaderError(f"no publication {publication_id}")
            if row[0]:
                raise LoaderError("that publication is already current")
            link.execute("UPDATE publications SET is_current = false WHERE is_current")
            link.execute("UPDATE publications SET is_current = true, note = %s WHERE id = %s",
                         [note.strip(), publication_id])
    return {"current_publication_id": publication_id, "note": note.strip()}


def status(link) -> dict:
    current = link.execute(
        "SELECT id, published_at, note FROM publications WHERE is_current").fetchone()
    last = link.execute(
        "SELECT id, status, note, error FROM ingestion_runs ORDER BY id DESC LIMIT 1").fetchone()
    return {
        "current_publication": current and dict(zip(("id", "published_at", "note"), current)),
        "publications": link.execute("SELECT count(*) FROM publications").fetchone()[0],
        "last_run": last and dict(zip(("id", "status", "note", "error"), last))}
