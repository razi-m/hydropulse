"""Run the access-test fixture against a new loopback-only PostgreSQL cluster.

Pass the PostgreSQL bin directory as the only argument. No project credentials
or existing database are used. This checks the test and intended role boundary
on the repository migrations. Optional second argument: local publication export directory.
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
tests = Path(__file__).resolve().parent
migrations = sorted((tests.parent / "migrations").glob("*.sql"))

with tempfile.TemporaryDirectory(prefix="hydropulse-pg-") as temp:
    folder = Path(temp)
    cluster = folder / "cluster"
    password = secrets.token_urlsafe(36)
    password_file = folder / "bootstrap"
    password_file.write_text(password, encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PG")}
    env["PGCLIENTENCODING"] = "UTF8"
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

        query("CREATE ROLE anon; CREATE ROLE authenticated;")
        for migration in migrations:
            query(migration.read_text(encoding="utf-8"))
        query((tests / "observation_cases.sql").read_text(encoding="utf-8"))
        query(check_sql)
        for role in ("anon", "authenticated"):
            visible = query(f"SET ROLE {role}; SELECT count(station_id) FROM readings;")
            if visible != "1":
                raise AssertionError(f"Unexpected pilot visibility for {role}")
            query(f"SET ROLE {role}; SELECT snapshot_id FROM readings;", "permission denied")
            query(f"SET ROLE {role}; DELETE FROM readings;", "permission denied")
        query("GRANT SELECT(local_path) ON source_snapshots TO anon;" + check_sql, "can read private ingestion data")
        query("REVOKE SELECT(local_path) ON source_snapshots FROM anon;")
        if len(sys.argv) > 2:
            sys.dont_write_bytecode = True
            from publication_fixture import verify_export
            verify_export(Path(sys.argv[2]), query)
            if len(sys.argv) > 4:
                import json
                for case in json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))["cases"]:
                    w = case["issued_warning"]
                    o = case["issued_outlook"]
                    args = [case["now"], case["station_last_measured_at"],w["measured_at"],w["status"],
                            o["available"],o["target_day"],case["is_rolled_back"]]
                    literals = ["NULL" if v is None else "'" + str(v).replace("'","''") + "'" for v in args]
                    actual = json.loads(query("SELECT row_to_json(r) FROM read_time_status("+",".join(literals)+") r"))
                    if actual != case["expected"]:
                        raise AssertionError(case["name"])
                print("Passed producer read-time vectors")
            if len(sys.argv) > 3:
                from browser_publication import verify_browser
                verify_browser(Path(sys.argv[3]), port, query, folder, bin_dir)
        if os.environ.get("HYDROPULSE_TEST_WRITER") == "1":
            query((tests.parent / "proposals/production_writer.sql").read_text(encoding="utf-8"))
            query((tests / "production_writer_cases.sql").read_text(encoding="utf-8"))
            prefix = "SET ROLE hydropulse_producer; "
            for operation in (
                "CREATE TABLE public.unrelated_table(id integer)",
                "SELECT secret FROM unrelated_private.records",
                "UPDATE public.publications SET processing_fingerprint='forbidden'",
                "DELETE FROM public.readings",
                "UPDATE public.issued_warnings SET action_text='forbidden'",
                "SELECT nextval('public.publications_id_seq')",
            ):
                query(prefix + operation + ";", "permission denied")
            query("SET ROLE anon; INSERT INTO public.publications DEFAULT VALUES;", "permission denied")
            query("SET ROLE authenticated; UPDATE public.stations SET is_pilot=true;", "permission denied")
            print("Passed: scoped writer ingestion, reading upsert, results, publication switch and rollback; prohibited DDL, private reads and writes denied.")
        print("Passed: privilege assertions, pilot-only visibility for both roles, denied column reads/writes and detection of an excessive grant.")
    finally:
        run("pg_ctl", "-D", cluster, "-w", "stop", "-m", "fast")
