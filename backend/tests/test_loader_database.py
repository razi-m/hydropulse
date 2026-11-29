"""Loader tests on a disposable PostgreSQL cluster created with initdb.

The cluster listens on 127.0.0.1, uses a random password and is destroyed after
the module. No existing database or credential is used. The agreed migrations are
read from ``HYDROPULSE_MIGRATIONS_DIR``; they aren't copied into this repository.
"""

import json
import os
import secrets
import socket
import subprocess
import tempfile
from datetime import timedelta
from pathlib import Path

import psycopg
import pytest

from backend.loader import __main__ as cli, connection, database
from backend.pipeline import run as pipeline
from backend.pipeline.store import LockHeld, sha256
from test_pipeline import END, ISSUED, SETTINGS, World, network, report

PG_BIN = Path(os.environ.get("HYDROPULSE_PG_BIN", r"C:\Program Files\PostgreSQL\18\bin"))
MIGRATIONS = Path(os.environ.get(
    "HYDROPULSE_MIGRATIONS_DIR",
    Path(__file__).resolve().parents[3] / "HydroPulse-Codex" / "db" / "migrations"))
TABLES = ("stations", "station_aliases", "areas", "source_snapshots", "readings",
          "daily_levels", "publications", "publication_snapshots", "model_versions",
          "model_version_snapshots", "publication_models", "station_model_evaluations",
          "issued_outlooks", "issued_warnings")


class Cluster:
    def __init__(self, port: int, password: str):
        self.port, self.password, self.made = port, password, 0

    def dsn(self, name: str) -> str:
        return (f"host=127.0.0.1 port={self.port} user=test_admin dbname={name} "
                f"password={self.password}")

    def connect(self, name: str = "postgres"):
        return psycopg.connect(self.dsn(name), autocommit=True)

    def new_database(self) -> str:
        self.made += 1
        name = f"loader_{self.made}"
        with self.connect() as link:
            link.execute(f"CREATE DATABASE {name} TEMPLATE template_migrated")
        return name


@pytest.fixture(scope="module")
def cluster():
    if not (PG_BIN / "initdb.exe").is_file() and not (PG_BIN / "initdb").is_file():
        pytest.skip("PostgreSQL binaries not found")
    migrations = sorted(MIGRATIONS.glob("*.sql"))
    if not migrations:
        pytest.skip("database migrations not found")
    environ = {k: v for k, v in os.environ.items() if not k.upper().startswith("PG")}
    with tempfile.TemporaryDirectory(prefix="hydropulse-loader-pg-") as temp:
        folder = Path(temp)
        data, secret = folder / "cluster", folder / "bootstrap"
        password = secrets.token_urlsafe(36)
        secret.write_text(password, encoding="ascii")

        def tool(name, *args):
            # Server processes can inherit pipes on Windows, so output goes to a file.
            with open(folder / "tools.log", "a") as log:
                subprocess.run([str(PG_BIN / name), *map(str, args)], env=environ, check=True,
                               stdin=subprocess.DEVNULL, stdout=log, stderr=log)

        tool("initdb", "-D", data, "-U", "test_admin", "-A", "scram-sha-256",
             "--pwfile", secret, "--no-locale", "--encoding=UTF8")
        secret.unlink()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        tool("pg_ctl", "-D", data, "-l", folder / "server.log", "-w", "start",
             "-o", f"-h 127.0.0.1 -p {port}")
        try:
            made = Cluster(port, password)
            with made.connect() as link:
                link.execute("CREATE ROLE anon")
                link.execute("CREATE ROLE authenticated")
                link.execute("CREATE DATABASE template_migrated")
            with made.connect("template_migrated") as link:
                for migration in migrations:
                    link.execute(migration.read_text(encoding="utf-8"))
            yield made
        finally:
            tool("pg_ctl", "-D", data, "-w", "stop", "-m", "fast")


class Target:
    """One fresh database and a synthetic local publication store."""

    def __init__(self, cluster: Cluster, root: Path):
        self.cluster, self.name = cluster, cluster.new_database()
        self.world = World(root)
        self.world.source(network())

    def publish(self, text=None, at=ISSUED):
        if text is not None:
            self.world.source(text)
        code, record = self.world.run(at=at)
        assert (code, record["status"]) == (0, "succeeded"), record

    def link(self):
        return connection.connect(self.cluster.dsn(self.name))

    def load(self, **options):
        with self.link() as link:
            return database.load(link, self.world.store.root, **options)

    def query(self, text, *values):
        with self.cluster.connect(self.name) as link:
            return link.execute(text, values or None).fetchall()

    def one(self, text, *values):
        return self.query(text, *values)[0][0]

    def execute(self, text):
        with self.cluster.connect(self.name) as link:
            link.execute(text)

    def counts(self):
        return {t: self.one(f"SELECT count(*) FROM {t}") for t in TABLES}

    def dump(self):
        """Every published row, to show that nothing changed."""
        return {t: sorted(map(repr, self.query(f"SELECT * FROM {t}"))) for t in TABLES}

    def runs(self):
        return self.query("SELECT status, note FROM ingestion_runs ORDER BY id")


@pytest.fixture
def target(cluster, tmp_path):
    return Target(cluster, tmp_path)


def station(target, name):
    return target.one("SELECT id FROM stations WHERE display_name = %s", name)


def replace_line(text, prefix, new):
    lines = text.splitlines(keepends=True)
    matches = [i for i, line in enumerate(lines) if line.startswith(prefix)]
    assert len(matches) == 1, prefix
    lines[matches[0]] = new
    return "".join(lines)


def revised():
    """Revise a value, drop a held row, make one day invalid and add two days."""
    text = network(end=END + timedelta(days=2))
    text = replace_line(text, "Steady,Hyderabad,1,17.45,78.45,10-06-2026 ",
                        "Steady,Hyderabad,1,17.45,78.45,10-06-2026 06:00,-10.321\n")
    text = replace_line(text, "Falls,Hyderabad,1,17.4,78.4,11-06-2026 ", "")
    return replace_line(text, "Steady,Hyderabad,1,17.45,78.45,12-06-2026 ",
                        "Steady,Hyderabad,1,17.45,78.45,12-06-2026 06:00,1.000\n")


def test_first_load_publishes_everything_once(target):
    target.publish()
    code, record = target.load()
    assert (code, record["status"]) == (0, "succeeded"), record
    store = target.world.store
    expected = store.read(store.current(), "manifest")["row_counts"]
    counts = target.counts()
    assert counts == {table: expected[table] for table in TABLES}
    load = record["counts"]["load"]
    assert load["readings_inserted"] == expected["readings"]
    assert load["daily_rows_differing_from_payload"] == 0
    assert load["readings_retained_absent_from_payload"] == 0
    assert "rows_read" in record["counts"]
    assert target.query("SELECT is_current FROM publications") == [(True,)]
    assert target.one("""SELECT count(*) FROM issued_warnings w JOIN issued_outlooks o
        ON o.id = w.outlook_id AND o.station_id = w.station_id
        AND o.publication_id = w.publication_id""") == expected["issued_warnings"]
    assert target.runs() == [("succeeded", "published 1")]
    assert target.one("SELECT count(*) FROM run_snapshots") == 1
    assert target.query("""SELECT resource_label, last_attempt_status,
        latest_published_md5 = latest_downloaded_md5, latest_measured_at IS NOT NULL,
        last_success_at IS NOT NULL FROM public_refresh_status""") == [
        ("Levels", "succeeded", True, True, True)]
    with target.cluster.connect(target.name) as link:
        link.execute("SET ROLE anon")
        seen = link.execute("SELECT area_name FROM v_current_status").fetchall()
        assert sorted(r[0] for r in seen) == ["Broken", "Falls", "Old", "Steady"]
        assert link.execute("""SELECT count(*) FROM v_current_status
            WHERE display_latitude IS NOT NULL OR display_longitude IS NOT NULL""").fetchone()[0] == 0
        assert link.execute("SELECT count(*) FROM v_public_snapshots").fetchone()[0] == 1
        for private in ("SELECT local_path FROM source_snapshots",
                        "SELECT * FROM ingestion_runs", "SELECT snapshot_id FROM readings"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                link.execute(private)


def test_identical_input_publishes_nothing_and_force_never_duplicates(target):
    target.publish()
    target.load()
    before = target.dump()
    code, record = target.load()
    assert (code, record["status"]) == (0, "skipped_unchanged")
    code, record = target.load(force=True)
    assert (code, record["status"]) == (0, "succeeded")
    assert "checked, not published again" in record["note"]
    assert target.dump() == before
    assert [r[0] for r in target.runs()] == ["succeeded", "skipped_unchanged", "succeeded"]
    assert target.one("SELECT last_attempt_status FROM public_refresh_status") == "succeeded"


def test_newer_snapshot_revises_and_absent_rows_are_retained(target):
    target.publish()
    target.load()
    steady, falls = station(target, "Steady"), station(target, "Falls")
    old_snapshot = target.one("SELECT max(id) FROM source_snapshots")
    target.publish(revised(), at=ISSUED + timedelta(days=2))
    code, record = target.load()
    assert (code, record["status"]) == (0, "succeeded"), record
    load = record["counts"]["load"]
    assert load["readings_inserted"] == 6  # two new days for the three current series
    assert load["readings_revised"] >= 2
    assert load["readings_retained_absent_from_payload"] == 1
    day = "SELECT median_depth_m, n_readings FROM daily_levels WHERE station_id=%s AND day=%s"
    assert str(target.query(day, steady, "2026-06-10")[0][0]) == "10.321"
    assert target.query(day, steady, "2026-06-12") == []  # only an invalid reading
    assert target.query(day, falls, "2026-06-11")[0][1] == 1  # retained
    assert target.one("""SELECT snapshot_id FROM readings WHERE station_id=%s
        AND (measured_at AT TIME ZONE 'Asia/Kolkata')::date = '2026-06-11'""",
                      falls) == old_snapshot
    assert load["daily_rows_deleted"] == 1
    assert load["daily_rows_differing_from_payload"] == 1  # the retained day
    assert target.query("SELECT id, is_current FROM publications ORDER BY id") == [
        (1, False), (2, True)]
    assert target.query("""SELECT publication_id, is_new_watch FROM issued_warnings
        WHERE station_id=%s ORDER BY 1""", falls) == [(1, True), (2, False)]
    assert target.one("""SELECT (last_measured_at AT TIME ZONE 'Asia/Kolkata')::date::text
        FROM stations WHERE id=%s""", steady) == "2026-11-29"
    assert target.one("""SELECT count(*) FROM public_refresh_status
        WHERE latest_published_md5 = latest_downloaded_md5""") == 1


def test_versions_with_identical_times_still_revise(target):
    """Publish and fetch times can tie to the second; the newer publication must win."""
    target.publish()
    target.load()
    target.publish(revised(), at=ISSUED + timedelta(days=2))
    with target.cluster.connect(target.name) as link:
        link.execute("""UPDATE source_snapshots SET fetched_at = '2000-01-01Z',
            source_last_modified = '2000-01-01Z'""")
    entry = target.world.store.current()
    held = {r["md5"] for r in target.world.store.read(entry, "source_snapshots")}
    path = target.world.store.folder(entry) / "tables" / "source_snapshots.json"
    before = sha256(path)
    rows = json.loads(path.read_text(encoding="utf-8"))
    for row in rows:
        row["fetched_at"] = row["source_last_modified"] = "2000-01-01T00:00:00+00:00"
    path.write_text(json.dumps(rows), encoding="utf-8", newline="\n")
    sums = path.parent.parent / "SHA256SUMS"
    sums.write_bytes(sums.read_bytes().replace(before.encode(), sha256(path).encode()))
    index_path = target.world.store.root / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    for item in index["publications"]:
        if item["publication_id"] == entry["publication_id"]:
            item["sums_sha256"] = sha256(sums)
    index_path.write_text(json.dumps(index), encoding="utf-8")
    code, record = target.load()
    assert held and (code, record["status"]) == (0, "succeeded"), record
    assert record["counts"]["load"]["readings_revised"] >= 2


def test_older_payload_is_refused(target):
    target.publish()
    target.publish(revised(), at=ISSUED + timedelta(days=2))
    target.load()
    before = target.dump()
    refreshed = "SELECT latest_downloaded_md5, latest_published_md5 FROM public_refresh_status"
    hashes = target.query(refreshed)
    code, record = target.load(local_publication=1)
    assert (code, record["status"]) == (2, "quality_gate_failed")
    assert record["gate_results"]["database_publication_not_newer"]["passed"] is False
    assert target.dump() == before and target.query(refreshed) == hashes
    assert target.one("SELECT last_attempt_status FROM public_refresh_status") \
        == "quality_gate_failed"


def test_model_rows_load_with_their_links(target):
    target.publish()
    target.load()
    evaluation = report()
    evaluation["station_id"] = station(target, "Falls")
    version = evaluation["model_version"]
    version.update(id="mv_" + "a" * 24, algorithm="xgboost", purpose="forecast",
                   training_label_source="none", scope="single_station",
                   station_id=evaluation["station_id"], training_subset_fingerprint="f",
                   cleaning_config_version="c", feature_config_version="f",
                   model_config_version="m", params={"a": 1}, seed=1,
                   training_cutoff="2026-01-01", code_version="x", periods={},
                   source_md5s=[target.one("SELECT md5 FROM source_snapshots")])
    folder = target.world.artifacts / "m1b"
    folder.mkdir()
    (folder / "report.json").write_text(json.dumps(evaluation), encoding="utf-8")
    target.publish(at=ISSUED + timedelta(hours=1))
    record = target.load()[1]
    assert record["status"] == "succeeded", record
    assert target.query("SELECT outcome FROM v_report_card") == [("failed",)]
    assert target.one("SELECT count(*) FROM model_version_snapshots") == 1
    assert target.one("SELECT count(*) FROM publication_models") == 1


def block_warnings(target):
    target.execute("""CREATE FUNCTION fail_load() RETURNS trigger LANGUAGE plpgsql AS
        $$ BEGIN RAISE EXCEPTION 'injected failure'; END $$;
        CREATE TRIGGER fail_load BEFORE INSERT ON issued_warnings
        FOR EACH ROW EXECUTE FUNCTION fail_load()""")


def test_failure_mid_load_leaves_nothing_visible_and_retries(target):
    target.publish()
    block_warnings(target)
    code, record = target.load()
    assert (code, record["status"]) == (1, "failed")
    assert "injected failure" in record["error"]
    assert str(target.world.root) not in record["error"]
    assert set(target.counts().values()) == {0}
    assert target.query("""SELECT status, error IS NOT NULL, finished_at IS NOT NULL
        FROM ingestion_runs""") == [("failed", True, True)]
    assert target.query("""SELECT last_attempt_status, last_success_at, latest_published_md5
        FROM public_refresh_status""") == [("failed", None, None)]
    target.execute("DROP TRIGGER fail_load ON issued_warnings")
    assert target.load()[1]["status"] == "succeeded"


def test_failure_keeps_the_current_publication_untouched(target):
    target.publish()
    target.load()
    before = target.dump()
    target.publish(revised(), at=ISSUED + timedelta(days=2))
    block_warnings(target)
    assert target.load()[1]["status"] == "failed"
    assert target.dump() == before


def test_database_constraint_errors_hold_no_row_values(target):
    target.publish()
    target.execute("ALTER TABLE issued_warnings ADD CONSTRAINT no_watch CHECK (status<>'watch')")
    record = target.load()[1]
    assert record["status"] == "failed" and "no_watch" in record["error"]
    assert "Failing row" not in record["error"] and "st_" not in record["error"]


@pytest.mark.parametrize("how", ["interrupted", "connection lost"])
def test_crash_mid_load_is_recovered_as_abandoned(target, monkeypatch, how):
    target.publish()
    original = database._publication

    def crash(link, *args):
        if how == "interrupted":
            raise KeyboardInterrupt
        target.query("SELECT pg_terminate_backend(%s, 5000)", link.info.backend_pid)
        return original(link, *args)

    monkeypatch.setattr(database, "_publication", crash)
    if how == "interrupted":
        with pytest.raises(KeyboardInterrupt):
            target.load()
    else:
        assert target.load()[1]["status"] == "failed"
    assert set(target.counts().values()) == {0}
    assert target.runs() == [("running", None)]
    monkeypatch.setattr(database, "_publication", original)
    record = target.load()[1]
    assert record["status"] == "succeeded" and record["recovered_runs"] == [1]
    assert target.runs()[0] == ("abandoned", "abandoned after crash")


def test_running_row_with_a_publication_is_recovered_as_succeeded(target):
    target.publish()
    target.load()
    target.execute("UPDATE ingestion_runs SET status='running', finished_at=NULL, note=NULL")
    record = target.load()[1]
    assert record["status"] == "skipped_unchanged" and record["recovered_runs"] == [1]
    assert target.runs()[0] == ("succeeded", "recovered after crash")


def test_concurrent_run_is_refused_without_writing(target, monkeypatch):
    target.publish()
    with target.cluster.connect(target.name) as holder:
        holder.execute("SELECT pg_advisory_lock(hashtext('hydropulse_pipeline'))")
        with pytest.raises(LockHeld):
            target.load()
        with pytest.raises(LockHeld), target.link() as link:
            database.rollback(link, 1, "note")
        monkeypatch.setenv(cli.DSN_VARIABLE, target.cluster.dsn(target.name))
        assert cli.main(["load", "--store", str(target.world.store.root)]) == database.BUSY
        assert target.runs() == []
    assert target.load()[1]["status"] == "succeeded"


def test_rollback_switches_only_the_current_pointer(target):
    target.publish()
    target.load()
    target.publish(revised(), at=ISSUED + timedelta(days=2))
    target.load()
    before = target.dump()
    with target.link() as link:
        for bad in ((1, " "), (2, "already current"), (99, "unknown")):
            with pytest.raises(database.LoaderError):
                database.rollback(link, *bad)
        database.rollback(link, 1, "bad input")
    assert target.query("SELECT id, is_current, note FROM publications ORDER BY id") == [
        (1, True, "bad input"), (2, False, None)]
    after = target.dump()
    assert {t for t in TABLES if after[t] != before[t]} == {"publications"}
    assert target.one("SELECT bool_and(is_rolled_back) FROM v_current_status") is True
    assert target.load()[1]["status"] == "skipped_unchanged"  # doesn't undo the rollback
    assert target.one("SELECT id FROM publications WHERE is_current") == 1


def test_tampered_payload_is_refused(target):
    target.publish()
    store = target.world.store
    path = store.folder(store.current()) / "tables" / "readings.csv"
    path.write_bytes(path.read_bytes().replace(b",ok,", b",suspect_jump,", 1))
    record = target.load()[1]
    assert record["status"] == "failed" and "checksum mismatch" in record["error"]
    assert set(target.counts().values()) == {0}


def test_available_outlook_is_refused_before_any_write(target):
    target.publish()
    store = target.world.store
    folder = store.folder(store.current())
    outlooks = store.read(store.current(), "issued_outlooks")
    outlooks[0].update(available=True, unavailable_reason=None, predicted_change_m=0.1,
                       predicted_depth_m=10.0)
    path = folder / "tables" / "issued_outlooks.json"
    before = sha256(path)
    path.write_text(json.dumps(outlooks), encoding="utf-8")
    # Re-seal the payload so that only the content rule can refuse it.
    sums = folder / "SHA256SUMS"
    sums.write_bytes(sums.read_bytes().replace(before.encode(), sha256(path).encode()))
    index = store.index()
    index["publications"][0]["sums_sha256"] = sha256(sums)
    (store.root / "index.json").write_text(json.dumps(index), encoding="utf-8")
    code, record = target.load()
    assert (code, record["status"]) == (1, "failed")
    assert "available outlook" in record["error"]
    assert set(target.counts().values()) == {0}


def test_invalidated_snapshot_is_not_published_again(target):
    target.publish()
    target.load()
    target.execute("UPDATE source_snapshots SET validation_status='invalid'")
    # A configuration change gives a new fingerprint over the same input file.
    _, record = pipeline.run(
        target.world.store, target.world.dirs, {**SETTINGS, "version": "test-2"},
        issued=ISSUED + timedelta(hours=1), artifacts_root=target.world.artifacts, notes={})
    assert record["status"] == "succeeded", record
    record = target.load()[1]
    assert record["status"] == "failed" and "marked invalid" in record["error"]
    assert target.one("SELECT count(*) FROM publications") == 1


def test_reviewed_coordinates_are_not_overwritten(target):
    target.publish()
    target.load()
    falls = station(target, "Falls")
    target.execute(f"""UPDATE stations SET coord_status='confirmed', coord_source='survey',
        display_latitude=17.41 WHERE id='{falls}'""")
    target.publish(revised(), at=ISSUED + timedelta(days=2))
    assert target.load()[1]["status"] == "succeeded"
    assert target.query("""SELECT coord_status, coord_source, display_latitude::text
        FROM stations WHERE id=%s""", falls) == [("confirmed", "survey", "17.410000")]


def test_command_line_load_status_and_rollback(target, monkeypatch, capsys):
    target.publish()
    monkeypatch.setenv(cli.DSN_VARIABLE, target.cluster.dsn(target.name))
    root = str(target.world.store.root)
    assert cli.main(["load", "--store", root, "--trigger", "initial"]) == 0
    assert json.loads(capsys.readouterr().out)["publication_id"] == 1
    assert cli.main(["status"]) == 0
    assert json.loads(capsys.readouterr().out)["publications"] == 1
    assert cli.main(["rollback", "1", "--note", "x"]) == 1
    assert "already current" in capsys.readouterr().err
