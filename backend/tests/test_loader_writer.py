"""The loader as the least-privilege login, and what that login can't do.

Every loader test of ``test_loader_database`` runs again here with the loader
connected as ``hydropulse_producer`` under the unchanged writer proposal.
"""

import psycopg
import pytest
from psycopg import errors, sql

import test_loader_database as base
from backend.loader import __main__ as cli, catalog, database, verify
from backend.pipeline import run as pipeline
from test_loader_cluster import (OWNER, WRITER, WriterTarget, prepare, reference,
                                 refusals, running_server)
from test_loader_database import revised, station
from test_pipeline import ISSUED, SETTINGS

# The whole existing suite, collected again against this module's ``target``.
for _name in dir(base):
    if _name.startswith("test_"):
        globals()[_name] = getattr(base, _name)

PUBLICATION_TABLES = (
    "stations", "station_aliases", "areas", "source_snapshots", "ingestion_runs",
    "run_snapshots", "readings", "daily_levels", "public_refresh_status", "publications",
    "publication_snapshots", "model_versions", "model_version_snapshots",
    "publication_models", "station_model_evaluations", "issued_outlooks", "issued_warnings")


@pytest.fixture(scope="module")
def cluster():
    with running_server() as server:
        prepare(server)
        yield server


@pytest.fixture
def target(cluster, tmp_path):
    return WriterTarget(cluster, tmp_path)


def test_loader_really_connects_as_the_writer(target):
    with target.link() as link:
        assert link.execute("SELECT current_user, session_user").fetchone() == (WRITER, WRITER)
        assert refusals(link) == []


def test_published_data_passes_source_verification(target):
    target.publish()
    target.load()
    with target.link() as link:
        result = verify.verify(link, target.world.store.root)
    assert result["matches"], result
    assert result["content"]["readings"]["database_rows"] > 0
    assert result["integrity"]["available_outlooks"] == 0


def test_verification_reports_a_changed_value(target):
    target.publish()
    target.load()
    falls = station(target, "Falls")
    target.execute(f"""UPDATE readings SET depth_m = depth_m + 0.001 WHERE (station_id,
        measured_at) = (SELECT station_id, measured_at FROM readings
                        WHERE station_id = '{falls}' LIMIT 1)""")
    with target.link() as link:
        result = verify.verify(link, target.world.store.root)
    assert not result["matches"] and result["problems"] == ["readings"]
    assert result["content"]["readings"]["first_differing_stations"] == [falls]


def test_local_dry_run_writes_nothing_and_predicts_the_load(target, monkeypatch, capsys):
    target.publish()
    root = str(target.world.store.root)
    monkeypatch.setenv(cli.DSN_VARIABLE, target.cluster.dsn(target.name))
    assert cli.main(["load", "--dry-run", "--store", root]) == 0
    assert '"would": "publish"' in capsys.readouterr().out
    assert set(target.counts().values()) == {0} and target.runs() == []
    target.load()
    before = target.dump()
    assert cli.main(["load", "--dry-run", "--store", root]) == 0
    assert '"would": "skipped_unchanged"' in capsys.readouterr().out
    target.publish(revised(), at=ISSUED + base.timedelta(days=2))
    assert cli.main(["load", "--dry-run", "--store", root]) == 0
    assert target.dump() == before and len(target.runs()) == 1
    target.load()
    assert cli.main(["load", "--dry-run", "--store", root, "--publication", "1"]) == 0
    assert '"would": "skipped_unchanged"' in capsys.readouterr().out


def test_dry_run_reports_an_older_payload_as_refused(target):
    from backend.loader import preflight
    target.publish()
    target.publish(revised(), at=ISSUED + base.timedelta(days=2))
    target.load()
    with target.link() as link:
        result = preflight.dry_run(link, target.world.store.root, 1)
    assert result["would"] == "refused"
    assert result["gate_results"]["database_publication_not_newer"]["passed"] is False


def test_reference_file_matches_the_committed_sql(cluster):
    found, held = reference(cluster), catalog.load_reference()
    for key in ("commit", "writer_commit", "migrations_sha256", "base", "writer"):
        assert found[key] == held[key], key


# -- what the writer holds -----------------------------------------------------
EXPECTED_UPDATES = {
    "areas": {"name", "boundary_geojson", "boundary_source"},
    "daily_levels": {"median_depth_m", "n_readings", "n_flagged"},
    "ingestion_runs": {"finished_at", "status", "processing_fingerprint", "counts",
                       "gate_results", "note", "error"},
    "public_refresh_status": {
        "resource_label", "last_attempt_at", "last_attempt_status", "last_success_at",
        "last_source_change_at", "latest_downloaded_md5", "latest_validated_md5",
        "latest_published_md5", "latest_measured_at"},
    "publications": {"is_current", "note"},
    "readings": {"depth_m", "quality_flag", "snapshot_id"},
    "source_snapshots": {
        "source_url", "size_bytes", "source_last_modified", "fetched_at", "local_path",
        "latest_measured_at", "validation_status", "validated_at", "validation_note",
        "retained"},
    "stations": {
        "source_name", "display_name", "district", "district_lgd_code", "display_latitude",
        "display_longitude", "coord_status", "coord_source", "coord_note", "is_pilot",
        "quality_note", "first_measured_at", "last_measured_at"}}


def test_privilege_matrix(target):
    with target.cluster.connect(target.name) as link, catalog.read_only(link):
        held = catalog.privileges(link, WRITER)
    tables = {key.split()[-1]: set(value) for key, value in held.items() if " table " in key}
    assert tables == {name: {"SELECT", "INSERT"} | ({"DELETE"} if name == "daily_levels"
                                                    else set())
                      for name in PUBLICATION_TABLES}
    updates: dict = {}
    for key, value in held.items():
        if " column " in key:
            assert value == ["UPDATE"], key
            table, column = key.split()[-1].split(".")
            updates.setdefault(table, set()).add(column)
    assert updates == EXPECTED_UPDATES
    assert not [key for key in held if " sequence " in key]
    assert held[f"grant {WRITER} schema public"] == ["USAGE"]


def test_what_public_gives_the_writer(target):
    with target.writer() as link:
        assert link.execute("""SELECT has_database_privilege(current_database(), 'CONNECT'),
            has_database_privilege(current_database(), 'TEMP'),
            has_database_privilege(current_database(), 'CREATE'),
            has_schema_privilege('public', 'CREATE')""").fetchone() == (True, True, False, False)
        # SECURITY DEFINER functions of the schema were revoked from PUBLIC.
        assert link.execute("""SELECT count(*) FROM pg_proc WHERE prosecdef
            AND pronamespace = 'public'::regnamespace
            AND has_function_privilege(oid, 'EXECUTE')""").fetchone()[0] == 0
        with pytest.raises(errors.FeatureNotSupported):  # trigger functions can't be called
            link.execute("SELECT public.reject_result_change()")
        for denied in ("SELECT * FROM public.station_map_point('x')",
                       "SELECT public.snapshot_is_published(1)"):
            with pytest.raises(errors.InsufficientPrivilege):
                link.execute(denied)


def test_temporary_privilege_is_needed_and_a_direct_grant_is_enough(target):
    target.publish()
    target.execute(f"REVOKE TEMPORARY ON DATABASE {target.name} FROM PUBLIC")
    with target.link() as link:
        assert refusals(link) == ["the role can't create temporary tables, which the "
                                  "loader needs"]
    code, record = target.load()
    assert (code, record["status"]) == (1, "failed") and "42501" in record["error"]
    assert set(target.counts().values()) == {0}
    target.execute(f"GRANT TEMPORARY ON DATABASE {target.name} TO hydropulse_writer")
    assert target.load()[1]["status"] == "succeeded"


def test_rights_postgresql_gives_every_login(target):
    """Not granted by the proposal, and not removable by it; recorded so they're known."""
    with target.writer() as link:
        link.execute("BEGIN")
        link.execute("CREATE TEMP TABLE scratch (x int)")
        assert link.execute("SELECT lo_create(0)").fetchone()[0]  # large objects
        link.execute(sql.SQL("ALTER ROLE {} SET statement_timeout = 0").format(
            sql.Identifier(WRITER)))
        link.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(
            sql.Identifier(WRITER), sql.Literal("changed-by-itself")))
        link.execute("ROLLBACK")


# -- what the writer can't do --------------------------------------------------
@pytest.fixture(scope="module")
def populated(cluster, tmp_path_factory):
    made = WriterTarget(cluster, tmp_path_factory.mktemp("populated"))
    made.publish()
    made.load()
    made.execute("""CREATE SCHEMA auth; CREATE TABLE auth.users (id int, phone text);
        INSERT INTO auth.users VALUES (1, 'fixture');
        CREATE SCHEMA unrelated_private; CREATE TABLE unrelated_private.records (secret text);
        CREATE TABLE public.unrelated (secret text);
        CREATE VIEW unrelated_private.v AS SELECT 1 AS x""")
    return made


NO_DELETE = [name for name in PUBLICATION_TABLES if name != "daily_levels"]
FIXED_UPDATES = [
    "issued_warnings SET action_text = 'x'", "issued_warnings SET status = 'watch'",
    "issued_outlooks SET available = false", "station_model_evaluations SET outcome = 'passed'",
    "publications SET processing_fingerprint = 'x'", "publications SET published_at = now()",
    "publications SET run_id = 1", "publication_snapshots SET snapshot_id = 1",
    "publication_models SET model_version_id = 'x'", "model_versions SET seed = 1",
    "model_version_snapshots SET snapshot_id = 1", "run_snapshots SET role = 'reused'",
    "station_aliases SET reason = 'x'", "stations SET source_latitude = 0",
    "stations SET source_key = 'x'", "stations SET id = 'st_000000000000'",
    "areas SET station_id = 'x'", "readings SET measured_at = now()",
    "readings SET station_id = 'x'", "daily_levels SET day = now()",
    "source_snapshots SET md5 = repeat('0', 32)", "ingestion_runs SET started_at = now()",
    "public_refresh_status SET resource_id = 'x'"]
FORBIDDEN = [
    # data definition
    "CREATE TABLE public.mine (x int)", "CREATE SCHEMA mine",
    "CREATE VIEW public.mine AS SELECT 1",
    "CREATE FUNCTION public.mine() RETURNS int LANGUAGE sql AS 'SELECT 1'",
    "ALTER TABLE public.readings ADD COLUMN mine int", "DROP TABLE public.readings",
    "DROP VIEW public.v_current_status", "CREATE INDEX ON public.readings (depth_m)",
    "CREATE DATABASE mine", "CREATE EXTENSION pgcrypto",
    # row-level security, triggers, constraints
    "ALTER TABLE public.readings DISABLE ROW LEVEL SECURITY",
    "ALTER TABLE public.issued_warnings DISABLE TRIGGER ALL",
    "ALTER TABLE public.issued_outlooks DROP CONSTRAINT measured_only_outlooks",
    "DROP TRIGGER preserve_result ON public.issued_warnings",
    "DROP POLICY publisher_read ON public.readings",
    "CREATE POLICY mine ON public.readings FOR DELETE USING (true)",
    "CREATE OR REPLACE FUNCTION public.reject_result_change() RETURNS trigger "
    "LANGUAGE plpgsql AS 'BEGIN RETURN NEW; END'",
    "SET session_replication_role = replica",
    # roles and escalation
    "CREATE ROLE mine", "ALTER ROLE hydropulse_producer SUPERUSER",
    "ALTER ROLE hydropulse_producer BYPASSRLS", "ALTER ROLE hydropulse_producer CREATEROLE",
    "ALTER ROLE hydropulse_producer CREATEDB", "ALTER ROLE owner_admin PASSWORD 'x'",
    "ALTER ROLE hydropulse_writer LOGIN", "DROP ROLE anon", "GRANT owner_admin TO anon",
    "GRANT hydropulse_writer TO anon", f"GRANT {OWNER} TO hydropulse_producer",
    "SET ROLE owner_admin", "SET ROLE test_admin", "SET ROLE anon",
    "SET ROLE pg_read_all_data", "SET SESSION AUTHORIZATION owner_admin",
    # truncate
    *(f"TRUNCATE public.{name} CASCADE" for name in PUBLICATION_TABLES),
    # history and issued records
    *(f"DELETE FROM public.{name}" for name in NO_DELETE),
    *(f"UPDATE public.{statement}" for statement in FIXED_UPDATES),
    # sequences
    "SELECT nextval('public.publications_id_seq')",
    "SELECT setval('public.publications_id_seq', 1)",
    "SELECT * FROM public.publications_id_seq",
    # other data and the server
    "SELECT * FROM auth.users", "SELECT * FROM unrelated_private.records",
    "SELECT * FROM unrelated_private.v", "SELECT * FROM public.unrelated",
    "INSERT INTO public.unrelated VALUES ('x')", "SELECT rolpassword FROM pg_authid",
    "SELECT * FROM public.v_current_status",
    "COPY public.readings TO PROGRAM 'whoami'", "COPY public.readings FROM 'C:/x.csv'",
    "SELECT pg_read_file('postgresql.conf')", "SELECT pg_reload_conf()",
    "ALTER SYSTEM SET log_statement = 'none'"]


@pytest.mark.parametrize("statement", FORBIDDEN)
def test_writer_is_denied(populated, statement):
    with populated.writer() as link:
        with pytest.raises(errors.InsufficientPrivilege):
            link.execute(statement)


def test_denials_changed_nothing(populated):
    before = populated.dump()
    with populated.writer() as link:
        # Grants without the grant option warn instead of failing; nothing is given.
        link.execute("GRANT SELECT ON public.readings TO anon")
        link.execute("REVOKE SELECT ON public.readings FROM anon")
    assert populated.dump() == before
    assert populated.one("SELECT bool_and(relrowsecurity) FROM pg_class WHERE relname = ANY(%s)",
                         list(PUBLICATION_TABLES))
    assert populated.one("SELECT has_column_privilege('anon', 'public.readings', "
                         "'depth_m', 'SELECT')")


def test_writer_cannot_issue_an_available_outlook(populated):
    row = """INSERT INTO public.issued_outlooks (publication_id, station_id, issued_at,
        measured_at, measurement_day, latest_depth_m, target_day, available,
        predicted_change_m, predicted_depth_m, model_version_id)
        SELECT publication_id, station_id, now(), now(), current_date, 1,
               current_date + 14, true, 0, 1, 'mv_000000000000000000000000'
        FROM public.issued_outlooks LIMIT 1"""
    with populated.writer() as link:
        with pytest.raises(errors.CheckViolation, match="measured_only_outlooks"):
            link.execute(row)
    assert populated.one("SELECT count(*) FROM issued_outlooks WHERE available") == 0


def test_writer_cannot_leave_no_current_publication(populated):
    with populated.writer() as link:
        with pytest.raises(errors.RaiseException, match="Missing current publication"):
            link.execute("UPDATE public.publications SET is_current = false")


# -- who may publish -----------------------------------------------------------
@pytest.mark.parametrize("user, expected", [
    ("test_admin", "administrator"), (OWNER, "administrator")])
def test_administrators_are_refused(target, user, expected):
    with target.cluster.connect(target.name, user) as link:
        found = "; ".join(refusals(link))
    assert expected in found and "owns database objects" in found
    assert "needs the login" in found


def _as_writer(target):
    with target.link() as link:
        return "; ".join(refusals(link))


@pytest.mark.parametrize("grant, revoke, expected", [
    (f"ALTER ROLE {WRITER} BYPASSRLS", f"ALTER ROLE {WRITER} NOBYPASSRLS", "rolbypassrls"),
    (f"ALTER ROLE {WRITER} CREATEROLE", f"ALTER ROLE {WRITER} NOCREATEROLE", "rolcreaterole"),
    (f"ALTER ROLE {WRITER} CREATEDB", f"ALTER ROLE {WRITER} NOCREATEDB", "rolcreatedb"),
    (f"CREATE ROLE helper_admin CREATEDB; GRANT helper_admin TO {WRITER}",
     "DROP ROLE helper_admin", "administrator"),
    (f"GRANT pg_read_all_data TO {WRITER}", f"REVOKE pg_read_all_data FROM {WRITER}",
     "member of hydropulse_writer only"),
    (f"GRANT UPDATE ON public.issued_warnings TO {WRITER}",
     f"REVOKE UPDATE ON public.issued_warnings FROM {WRITER}", "privileges or policies differ"),
    (f"GRANT DELETE ON public.readings TO hydropulse_writer",
     "REVOKE DELETE ON public.readings FROM hydropulse_writer", "privileges or policies differ"),
    ("CREATE POLICY extra ON public.publications FOR DELETE TO hydropulse_writer USING (true)",
     "DROP POLICY extra ON public.publications", "privileges or policies differ"),
    (f"GRANT CREATE ON SCHEMA public TO {WRITER}",
     f"REVOKE CREATE ON SCHEMA public FROM {WRITER}", "create database objects"),
    (f"CREATE SCHEMA elsewhere; CREATE TABLE elsewhere.t (x int); "
     f"GRANT USAGE ON SCHEMA elsewhere TO {WRITER}; GRANT INSERT ON elsewhere.t TO PUBLIC",
     "DROP SCHEMA elsewhere CASCADE", "outside the publication schema"),
    ("CREATE TABLE public.another (x int); GRANT SELECT ON public.another TO hydropulse_writer",
     "DROP TABLE public.another", "privileges or policies differ"),
    ("CREATE FUNCTION public.elevated() RETURNS int LANGUAGE sql SECURITY DEFINER "
     "AS 'SELECT 1'", "DROP FUNCTION public.elevated()", "SECURITY DEFINER"),
    ("ALTER TABLE public.readings DISABLE ROW LEVEL SECURITY",
     "ALTER TABLE public.readings ENABLE ROW LEVEL SECURITY", "schema differs"),
    ("GRANT SELECT (local_path) ON public.source_snapshots TO anon",
     "REVOKE SELECT (local_path) ON public.source_snapshots FROM anon", "schema differs"),
    ("ALTER TABLE public.issued_outlooks DROP CONSTRAINT measured_only_outlooks",
     "SELECT 1", "schema differs")])
def test_a_widened_writer_or_changed_schema_is_refused(target, grant, revoke, expected):
    assert _as_writer(target) == ""
    target.execute(grant)
    try:
        assert expected in _as_writer(target)
    finally:
        target.execute(revoke)  # role changes outlive the database


def test_another_login_with_the_same_grants_is_refused(target):
    password = "disposable-only"
    target.execute(f"CREATE ROLE other_login LOGIN PASSWORD '{password}' "
                   "IN ROLE hydropulse_writer")
    try:
        with psycopg.connect(host="127.0.0.1", port=target.cluster.port, dbname=target.name,
                             user="other_login", password=password, autocommit=True) as link:
            assert "needs the login" in "; ".join(refusals(link))
    finally:
        target.execute("DROP ROLE other_login")


def test_switched_session_is_refused(target):
    with target.cluster.connect(target.name) as link:
        link.execute(f"SET ROLE {WRITER}")
        assert "switched roles" in "; ".join(refusals(link))


def test_rollback_and_reload_as_writer_keep_views_consistent(target):
    target.publish()
    target.load()
    target.publish(revised(), at=ISSUED + base.timedelta(days=2))
    target.load()
    with target.link() as link:
        database.rollback(link, 1, "fixture")
        database.rollback(link, 2, "roll forward")
    assert target.one("SELECT bool_or(is_rolled_back) FROM v_current_status") is False


def test_verification_accepts_times_kept_from_an_earlier_publication(target):
    target.publish()
    target.load()
    # A configuration change publishes the same input file again, validated later.
    _, record = pipeline.run(
        target.world.store, target.world.dirs, {**SETTINGS, "version": "test-2"},
        issued=ISSUED + base.timedelta(hours=1), artifacts_root=target.world.artifacts,
        notes={})
    assert record["status"] == "succeeded", record
    assert target.load()[1]["status"] == "succeeded"
    with target.link() as link:
        result = verify.verify(link, target.world.store.root)
    assert result["matches"], result
    assert result["tables"]["source_snapshots"]["kept_from_earlier_publication"] == {
        "validated_at": 1}
