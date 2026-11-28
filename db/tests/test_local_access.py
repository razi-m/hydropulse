"""Run the access-test fixture against a new loopback-only PostgreSQL cluster.

Pass the PostgreSQL bin directory as the only argument. No project credentials
or existing database are used. This checks the test and intended role boundary
before CT-10 agreement; it does not certify a production migration.
"""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile

bin_dir = Path(sys.argv[1]).resolve()
check_sql = Path(__file__).with_name("observation_grants.sql").read_text(encoding="utf-8")
fixture = """
CREATE ROLE anon;
CREATE ROLE authenticated;
CREATE TABLE stations(id integer primary key, is_pilot boolean, source_key text);
CREATE TABLE areas(id integer);
CREATE TABLE readings(station_id integer references stations, quality_flag text, snapshot_id integer);
CREATE TABLE daily_levels(median_depth_m numeric);
CREATE TABLE source_snapshots(local_path text, validation_note text);
CREATE TABLE ingestion_runs(id integer);
CREATE TABLE station_aliases(id integer);
CREATE TABLE run_snapshots(id integer);
CREATE TABLE public_refresh_status(last_success_at timestamptz);
INSERT INTO stations VALUES (1,true,'fixture-1'),(2,false,'fixture-2');
INSERT INTO readings VALUES (1,'ok',1),(2,'suspect_jump',2);
ALTER TABLE readings ENABLE ROW LEVEL SECURITY;
CREATE POLICY pilot_reads ON readings FOR SELECT TO anon,authenticated USING
  (station_id IN (SELECT id FROM stations WHERE is_pilot));
GRANT SELECT(id,is_pilot) ON stations TO anon,authenticated;
GRANT SELECT(station_id,quality_flag) ON readings TO anon,authenticated;
GRANT SELECT(median_depth_m) ON daily_levels TO anon,authenticated;
GRANT SELECT(last_success_at) ON public_refresh_status TO anon,authenticated;
"""

with tempfile.TemporaryDirectory(prefix="hydropulse-pg-") as temp:
    folder = Path(temp)
    cluster = folder / "cluster"
    password = secrets.token_urlsafe(36)
    password_file = folder / "bootstrap"
    password_file.write_text(password, encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PG")}
    env["PGPASSWORD"] = password

    def run(tool, *args, sql=None, expected_error=None):
        result = subprocess.run([str(bin_dir / tool), *map(str, args)], input=sql,
                                env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if expected_error is None and result.returncode == 0:
            return result.stdout.strip()
        if expected_error and result.returncode and expected_error in result.stderr:
            return None
        raise RuntimeError(f"{tool} unexpected result: {result.stderr}")

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    run("initdb", "-D", cluster, "-U", "test_admin", "-A", "scram-sha-256",
        "--pwfile", password_file, "--no-locale", "--encoding=UTF8")
    password_file.unlink()
    # Windows server processes can inherit capture pipes and keep communicate() waiting.
    with (folder / "startup.log").open("w") as log:
        subprocess.run([str(bin_dir / "pg_ctl"), "-D", str(cluster), "-l", str(folder / "server.log"),
                        "-w", "start", "-o", f"-h 127.0.0.1 -p {port}"], env=env, check=True,
                       stdin=subprocess.DEVNULL, stdout=log, stderr=log)
    try:
        def query(sql, expected_error=None):
            return run("psql", "-XqAt", "-v", "ON_ERROR_STOP=1", "-h", "127.0.0.1",
                       "-p", port, "-U", "test_admin", "-d", "postgres", sql=sql, expected_error=expected_error)

        query(fixture + check_sql)
        for role in ("anon", "authenticated"):
            visible = query(f"SET ROLE {role}; SELECT station_id FROM readings ORDER BY station_id;")
            if visible != "1":
                raise AssertionError(f"Unexpected pilot visibility for {role}")
            query(f"SET ROLE {role}; SELECT snapshot_id FROM readings;", "permission denied")
            query(f"SET ROLE {role}; INSERT INTO readings VALUES (1,'ok',1);", "permission denied")
        query("GRANT SELECT(local_path) ON source_snapshots TO anon;" + check_sql, "can read private ingestion data")
        print("Passed: privilege assertions, pilot-only visibility for both roles, denied column reads/writes and detection of an excessive grant.")
    finally:
        run("pg_ctl", "-D", cluster, "-w", "stop", "-m", "fast")
