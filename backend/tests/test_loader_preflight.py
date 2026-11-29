"""Preflight against the migrations alone, which is the live state before the writer exists."""

import copy

import pytest

from backend.loader import catalog, preflight
from test_loader_cluster import OWNER, prepare, running_server


@pytest.fixture(scope="module")
def server():
    with running_server() as made:
        prepare(made, writer=False)
        yield made


@pytest.fixture
def name(server):
    return server.new_database("template_schema")


def report(server, name):
    """As the preflight runs live: the owner, in a read-only session."""
    with server.connect(name, OWNER) as link:
        link.execute("SET default_transaction_read_only = on")
        return preflight.run(link)


def test_agreed_schema_matches_and_owner_may_not_publish(server, name):
    found = report(server, name)
    assert found["schema"]["matches"], found["schema"]
    assert found["writer"] == {"group_exists": False, "login_exists": False}
    assert set(found["row_counts"].values()) == {0} and len(found["row_counts"]) == 17
    verdict = found["verdict"]
    assert verdict["publication_tables_empty"] and not verdict["may_publish_with_this_connection"]
    assert "the dedicated writer role doesn't exist" in verdict["blocking"]
    assert any("administrator" in why for why in verdict["blocking"])
    assert found["public_pseudo_role"]["security_definer_functions"] == []
    assert "password" not in str(found["connected_role"]).lower()


def test_unrelated_objects_are_listed_and_do_not_fail_the_schema(server, name):
    with server.connect(name) as link:
        link.execute("""CREATE SCHEMA elsewhere; CREATE TABLE elsewhere.t (x int);
            CREATE TABLE public.unrelated (x int);
            CREATE FUNCTION public.helper() RETURNS int LANGUAGE sql AS 'SELECT 1'""")
    found = report(server, name)
    assert found["schema"]["matches"], found["schema"]
    assert found["schema"]["other_objects"] == ["helper()", "unrelated"]
    assert {"schema": "elsewhere", "tables": 1, "views": 0} in found["surroundings"]["schemas"]


@pytest.mark.parametrize("change, kind", [
    ("ALTER TABLE public.readings ADD COLUMN extra int", "unexpected"),
    ("ALTER TABLE public.readings ALTER depth_m TYPE numeric(9,3) "
     "USING depth_m", "changed"),
    ("ALTER TABLE public.areas DROP CONSTRAINT areas_check", "missing"),
    ("ALTER TABLE public.stations DISABLE ROW LEVEL SECURITY", "changed"),
    ("DROP POLICY pilot_areas ON public.areas", "missing"),
    ("ALTER POLICY public_station ON public.stations USING (true)", "changed"),
    ("CREATE POLICY extra ON public.ingestion_runs FOR SELECT TO anon USING (true)",
     "unexpected"),
    ("GRANT SELECT ON public.ingestion_runs TO anon", "unexpected"),
    ("GRANT SELECT (source_key) ON public.stations TO authenticated", "unexpected"),
    ("REVOKE SELECT ON public.areas FROM anon", "missing"),
    ("ALTER VIEW public.v_current_status SET (security_invoker = false)", "changed"),
    ("CREATE OR REPLACE VIEW public.v_public_snapshots WITH (security_invoker=true) AS "
     "SELECT resource_id,md5,source_last_modified,fetched_at,latest_measured_at,"
     "validation_status FROM public.source_snapshots WHERE false", "changed"),
    ("ALTER TABLE public.issued_warnings DISABLE TRIGGER preserve_result", "changed"),
    ("CREATE OR REPLACE FUNCTION public.reject_result_change() RETURNS trigger LANGUAGE "
     "plpgsql SET search_path=pg_catalog AS 'BEGIN RETURN NEW; END'", "changed"),
    ("DROP INDEX public.reading_station_recent", "missing"),
    ("DROP VIEW public.v_report_card", "missing"),
    ("GRANT EXECUTE ON FUNCTION public.snapshot_is_published(bigint) TO PUBLIC", "unexpected")])
def test_schema_drift_is_reported(server, name, change, kind):
    with server.connect(name, OWNER) as link:
        link.execute(change)
    found = report(server, name)
    assert not found["schema"]["matches"]
    assert found["schema"][kind], found["schema"]
    assert "the schema differs from the agreed migrations" in found["verdict"]["blocking"]


def test_preflight_runs_only_reads(server, name):
    """The server log of statements holds only reads, transaction control and settings."""
    with server.connect(name, OWNER) as link:
        link.execute("SET default_transaction_read_only = on")
        sent = []
        original = type(link).cursor

        class Recording(original(link).__class__):
            def execute(self, query, *args, **kwargs):
                sent.append(str(query))
                return super().execute(query, *args, **kwargs)

        link.cursor_factory = Recording
        preflight.run(link)
    words = {text.split()[0].upper() for text in sent}
    assert sent and words <= {"SELECT", "WITH", "BEGIN", "ROLLBACK"}, words


def test_comparison_separates_other_objects():
    expected = {"relation a": {"kind": "r"}, "grant anon table a": ["SELECT"]}
    actual = copy.deepcopy(expected)
    actual.update({"relation b": {"kind": "r"}, "column b.x": {}, "grant anon table b": []})
    result = catalog.compare(expected, actual)
    assert result["matches"] and result["other_objects"] == ["b"]
    actual["grant anon schema public"] = ["CREATE"]
    assert not catalog.compare(expected, actual)["matches"]
