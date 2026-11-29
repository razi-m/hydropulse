"""Readings, daily levels and station times (Schema sections 3.7 and 3.8).

Everything here runs inside the caller's publication transaction.
"""

from psycopg import sql
from psycopg.types.json import Jsonb

from . import source
from .errors import LoaderError


def _copy(link, name: str, data: bytes) -> None:
    columns = sql.SQL(", ").join(map(sql.Identifier, source.CSV_HEADERS[name]))
    query = sql.SQL("COPY {} ({}) FROM STDIN (FORMAT csv, HEADER true)").format(
        sql.Identifier("incoming_" + name), columns)
    view = memoryview(data)
    with link.cursor() as cursor, cursor.copy(query) as stream:
        for start in range(0, len(view), 1 << 20):
            stream.write(view[start:start + (1 << 20)])


def _readings(link, data: bytes) -> dict:
    """Upsert readings (newer snapshot wins) and note the affected station-days."""
    link.execute("""CREATE TEMP TABLE incoming_readings (
        station_id text, measured_at timestamptz, depth_m numeric(8,3), quality_flag text,
        resource_id text, md5 text) ON COMMIT DROP""")
    _copy(link, "readings", data)
    link.execute("ANALYZE incoming_readings")
    # Precedence (TRD 15.4): within a resource the newer published version wins;
    # across resources the file with the later newest measurement, then resource id.
    link.execute("""CREATE TEMP TABLE changes ON COMMIT DROP AS
        SELECT i.station_id, i.measured_at, i.depth_m, i.quality_flag, n.id AS snapshot_id,
          r.station_id IS NULL AS is_new,
          r.station_id IS NOT NULL AND (r.depth_m, r.quality_flag)
            IS DISTINCT FROM (i.depth_m, i.quality_flag) AS differs,
          r.snapshot_id IS DISTINCT FROM n.id AS moved,
          r.station_id IS NULL OR r.snapshot_id = n.id OR CASE
            WHEN n.resource_id = o.resource_id THEN
              -- A tie goes to the incoming file: an older publication is refused
              -- before this point, and times are only kept to the second.
              (coalesce(n.source_last_modified, n.fetched_at), n.fetched_at)
              >= (coalesce(o.source_last_modified, o.fetched_at), o.fetched_at)
            ELSE (coalesce(n.latest_measured_at, '-infinity'), n.resource_id COLLATE "C")
              > (coalesce(o.latest_measured_at, '-infinity'), o.resource_id COLLATE "C")
          END AS wins
        FROM incoming_readings i
        JOIN source_snapshots n USING (resource_id, md5)
        LEFT JOIN readings r USING (station_id, measured_at)
        LEFT JOIN source_snapshots o ON o.id = r.snapshot_id""")
    link.execute("ANALYZE changes")
    expected = link.execute("SELECT count(*) FROM incoming_readings").fetchone()[0]
    total, inserted, revised, resupplied, older = link.execute("""SELECT count(*),
        count(*) FILTER (WHERE is_new),
        count(*) FILTER (WHERE differs AND wins),
        count(*) FILTER (WHERE NOT is_new AND NOT differs AND moved AND wins),
        count(*) FILTER (WHERE NOT wins) FROM changes""").fetchone()
    if total != expected:
        raise LoaderError("some readings name an unknown snapshot")
    link.execute("""INSERT INTO readings
          (station_id, measured_at, depth_m, quality_flag, snapshot_id)
        SELECT station_id, measured_at, depth_m, quality_flag, snapshot_id FROM changes
        WHERE wins AND (is_new OR differs OR moved)
        ON CONFLICT (station_id, measured_at) DO UPDATE SET depth_m = excluded.depth_m,
          quality_flag = excluded.quality_flag, snapshot_id = excluded.snapshot_id""")
    retained = link.execute("""SELECT count(*) FROM readings r WHERE NOT EXISTS
        (SELECT 1 FROM changes i WHERE i.station_id = r.station_id
         AND i.measured_at = r.measured_at)""").fetchone()[0]
    link.execute("""CREATE TEMP TABLE affected ON COMMIT DROP AS
        SELECT DISTINCT station_id, (measured_at AT TIME ZONE 'Asia/Kolkata')::date AS day
        FROM changes WHERE wins AND (is_new OR differs)""")
    link.execute("ANALYZE affected")
    return {"readings_in_payload": expected, "readings_inserted": inserted,
            "readings_revised": revised, "readings_resupplied_unchanged": resupplied,
            "readings_older_snapshot_ignored": older,
            "readings_retained_absent_from_payload": retained}


def _daily(link, data: bytes) -> dict:
    """Recompute affected station-days from the stored readings."""
    link.execute("""CREATE TEMP TABLE incoming_daily_levels (
        station_id text, day date, median_depth_m numeric(8,3), n_readings smallint,
        n_flagged smallint) ON COMMIT DROP""")
    _copy(link, "daily_levels", data)
    link.execute("ANALYZE incoming_daily_levels")
    # The two discrete medians give the exact numeric median.
    link.execute("""CREATE TEMP TABLE computed ON COMMIT DROP AS
        SELECT station_id, day,
          round((percentile_disc(0.5) WITHIN GROUP (ORDER BY depth_m)
                   FILTER (WHERE quality_flag = 'ok')
               + percentile_disc(0.5) WITHIN GROUP (ORDER BY depth_m DESC)
                   FILTER (WHERE quality_flag = 'ok')) / 2, 3)::numeric(8,3) AS median_depth_m,
          count(*) FILTER (WHERE quality_flag = 'ok') AS n_readings,
          count(*) FILTER (WHERE quality_flag <> 'ok') AS n_flagged
        FROM (SELECT station_id, depth_m, quality_flag,
                (measured_at AT TIME ZONE 'Asia/Kolkata')::date AS day
              FROM readings WHERE station_id IN (SELECT station_id FROM affected)) r
        JOIN affected USING (station_id, day)
        GROUP BY station_id, day""")
    link.execute("ANALYZE computed")
    # Where the day holds the producer's counts, a 0.001 m difference is only the
    # rounding of a two-value median; the producer's value is kept so stored levels
    # agree with the issued records.
    aligned = link.execute("""UPDATE computed c SET median_depth_m = p.median_depth_m
        FROM incoming_daily_levels p
        WHERE p.station_id = c.station_id AND p.day = c.day
          AND p.n_readings = c.n_readings AND p.n_flagged = c.n_flagged
          AND abs(p.median_depth_m - c.median_depth_m) = 0.001""").rowcount
    deleted = link.execute("""DELETE FROM daily_levels d USING computed c
        WHERE d.station_id = c.station_id AND d.day = c.day AND c.n_readings = 0""").rowcount
    written = link.execute("""INSERT INTO daily_levels AS cur
          (station_id, day, median_depth_m, n_readings, n_flagged)
        SELECT station_id, day, median_depth_m, n_readings, n_flagged FROM computed
        WHERE n_readings >= 1
        ON CONFLICT (station_id, day) DO UPDATE SET median_depth_m = excluded.median_depth_m,
          n_readings = excluded.n_readings, n_flagged = excluded.n_flagged
        WHERE (cur.median_depth_m, cur.n_readings, cur.n_flagged) IS DISTINCT FROM
          (excluded.median_depth_m, excluded.n_readings, excluded.n_flagged)""").rowcount
    differing = link.execute("""SELECT count(*) FROM incoming_daily_levels p
        FULL JOIN daily_levels d ON d.station_id = p.station_id AND d.day = p.day
        WHERE p.station_id IS NULL OR d.station_id IS NULL OR
          (p.median_depth_m, p.n_readings, p.n_flagged) IS DISTINCT FROM
          (d.median_depth_m, d.n_readings, d.n_flagged)""").fetchone()[0]
    return {"station_days_affected": link.execute("SELECT count(*) FROM affected").fetchone()[0],
            "daily_rows_written": written, "daily_rows_deleted": deleted,
            "daily_rounding_aligned": aligned, "daily_rows_differing_from_payload": differing}


def _station_times(link, stations: list) -> None:
    """First and last valid times follow the readings now stored (TRD 5.3.5)."""
    link.execute("""
        WITH incoming AS (SELECT * FROM jsonb_to_recordset(%s) AS i
            (id text, first_measured_at timestamptz, last_measured_at timestamptz)),
        held AS (SELECT station_id,
            min(measured_at) FILTER (WHERE quality_flag = 'ok') AS first_at,
            max(measured_at) FILTER (WHERE quality_flag = 'ok') AS last_at
            FROM readings GROUP BY station_id),
        final AS (SELECT i.id,
            CASE WHEN h.station_id IS NULL THEN i.first_measured_at ELSE h.first_at END AS first_at,
            CASE WHEN h.station_id IS NULL THEN i.last_measured_at ELSE h.last_at END AS last_at
            FROM incoming i LEFT JOIN held h ON h.station_id = i.id)
        UPDATE stations s SET first_measured_at = f.first_at, last_measured_at = f.last_at
        FROM final f WHERE s.id = f.id AND (s.first_measured_at, s.last_measured_at)
          IS DISTINCT FROM (f.first_at, f.last_at)""", [Jsonb(stations)])


def load_measurements(link, csv: dict, stations: list) -> dict:
    counts = _readings(link, csv["readings"])
    counts.update(_daily(link, csv["daily_levels"]))
    _station_times(link, stations)
    return counts
