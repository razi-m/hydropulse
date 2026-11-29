"""Read-only preflight and dry run. Nothing here writes."""

from . import catalog, database, source
from .catalog import SYSTEM, WRITER_GROUP, WRITER_LOGIN, rows

SETTINGS = ("server_version", "default_transaction_read_only", "transaction_read_only",
            "statement_timeout", "lock_timeout", "idle_in_transaction_session_timeout",
            "password_encryption", "row_security", "TimeZone")


def _row_counts(link, reference: dict) -> dict:
    present = {r["name"] for r in rows(link, """SELECT c.relname AS name FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind IN ('r','p')
          AND has_table_privilege(c.oid, 'SELECT')""")}
    wanted = sorted(k.split(" ", 1)[1] for k, v in reference["base"].items()
                    if k.startswith("relation ") and v["kind"] == "r")
    counts = {}
    for name in wanted:
        if name in present:
            # The name comes from the committed reference file.
            counts[name] = rows(link, f'SELECT count(*) AS n FROM public."{name}"')[0]["n"]
        else:
            counts[name] = None  # absent or not readable by this role
    return counts


def _surroundings(link) -> dict:
    """What else the database holds, so that it can be left alone."""
    return {
        "schemas": rows(link, f"""SELECT n.nspname::text AS schema,
            count(c.oid) FILTER (WHERE c.relkind IN ('r','p')) AS tables,
            count(c.oid) FILTER (WHERE c.relkind IN ('v','m')) AS views
            FROM pg_namespace n LEFT JOIN pg_class c ON c.relnamespace = n.oid
            WHERE {SYSTEM} GROUP BY 1 ORDER BY 1"""),
        "extensions": rows(link, """SELECT e.extname::text AS name, e.extversion AS version,
            n.nspname::text AS schema FROM pg_extension e
            JOIN pg_namespace n ON n.oid = e.extnamespace ORDER BY 1"""),
        "roles": rows(link, f"""SELECT rolname::text AS name, rolcanlogin AS login,
            {', '.join(catalog.ATTRIBUTES)} FROM pg_roles WHERE rolname !~ '^pg_' ORDER BY 1"""),
        "event_triggers": [r["name"] for r in rows(
            link, "SELECT evtname::text AS name FROM pg_event_trigger ORDER BY 1")],
        "migration_history_tables": [r["name"] for r in rows(link, """
            SELECT n.nspname || '.' || c.relname AS name FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE c.relkind = 'r' AND c.relname = 'schema_migrations' ORDER BY 1""")],
        "database_bytes": rows(
            link, "SELECT pg_database_size(current_database()) AS n")[0]["n"]}


def _everyone(link) -> dict:
    """What any role, the future writer included, receives through ``PUBLIC``."""
    visible = f"{SYSTEM} AND has_schema_privilege('public', n.oid, 'USAGE')"
    return {
        "database": [r["p"] for r in rows(link, """SELECT p FROM
            unnest(ARRAY['CONNECT','TEMP','CREATE']) p
            WHERE has_database_privilege('public', current_database(), p)""")],
        "schemas": rows(link, f"""SELECT n.nspname::text AS schema,
            has_schema_privilege('public', n.oid, 'CREATE') AS can_create
            FROM pg_namespace n WHERE {visible} ORDER BY 1"""),
        "relations": rows(link, f"""SELECT n.nspname || '.' || c.relname AS name,
            array_remove(ARRAY[
              CASE WHEN has_table_privilege('public', c.oid, 'SELECT') THEN 'SELECT' END,
              CASE WHEN has_table_privilege('public', c.oid, 'INSERT') THEN 'INSERT' END,
              CASE WHEN has_table_privilege('public', c.oid, 'UPDATE') THEN 'UPDATE' END,
              CASE WHEN has_table_privilege('public', c.oid, 'DELETE') THEN 'DELETE' END,
              CASE WHEN has_table_privilege('public', c.oid, 'TRUNCATE') THEN 'TRUNCATE' END
            ], NULL) AS privileges
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE {visible} AND c.relkind IN ('r','p','v','m','f')
              AND has_table_privilege('public', c.oid, 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE')
            ORDER BY 1"""),
        "security_definer_functions": [r["name"] for r in rows(link, f"""
            SELECT DISTINCT n.nspname || '.' || p.proname AS name FROM pg_proc p
            JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE {visible} AND p.prosecdef AND has_function_privilege('public', p.oid, 'EXECUTE')
            ORDER BY 1""")]}


def run(link, reference: dict | None = None) -> dict:
    """Describe the target and say whether it may be published to."""
    reference = reference or catalog.load_reference()
    with catalog.read_only(link):
        settings = {name: rows(link, "SELECT current_setting(%s, true) AS v", name)[0]["v"]
                    for name in SETTINGS}
        tls = rows(link, """SELECT ssl, version, cipher FROM pg_stat_ssl
            WHERE pid = pg_backend_pid()""")
        role = catalog.role_report(link)
        found = catalog.fingerprint(link)
        schema = catalog.compare(reference["base"], found["base"])
        writer = {"group_exists": catalog.role_exists(link, WRITER_GROUP),
                  "login_exists": catalog.role_exists(link, WRITER_LOGIN)}
        if found["writer"] is not None:
            writer["comparison"] = catalog.compare_writer(reference, found["writer"])
            if writer["login_exists"]:
                writer["writable_outside_publication_schema"] = catalog.writable_elsewhere(
                    link, WRITER_LOGIN)
        counts = _row_counts(link, reference)
        refusals = catalog.publication_refusals(link, reference)
        report = {
            "reference_commit": reference["commit"], "database": rows(
                link, "SELECT current_database()::text AS d")[0]["d"],
            "settings": settings,
            "server_side_tls": tls[0] if tls else None,
            "connected_role": role, "publication_refusals_for_this_role": refusals,
            "schema": schema, "writer": writer, "row_counts": counts,
            "public_pseudo_role": _everyone(link), "surroundings": _surroundings(link)}
    blocking = []
    if not schema["matches"]:
        blocking.append("the schema differs from the agreed migrations")
    if not (writer["group_exists"] and writer["login_exists"]):
        blocking.append("the dedicated writer role doesn't exist")
    elif not writer["comparison"]["matches"]:
        blocking.append("the writer's privileges differ from the reviewed proposal")
    if any(value is None for value in counts.values()):
        blocking.append("some publication tables are absent or unreadable")
    blocking += [f"this connection: {why}" for why in refusals]
    report["verdict"] = {
        "schema_matches": schema["matches"],
        "publication_tables_empty": all(value == 0 for value in counts.values()),
        "may_publish_with_this_connection": not blocking, "blocking": blocking}
    return report


def dry_run(link, store, local_publication: int | None = None) -> dict:
    """What ``load`` would do, found by reading only."""
    data = source.read(store, local_publication)
    mark = data.manifest["processing_fingerprint"]
    with catalog.read_only(link):
        done = rows(link, "SELECT id FROM public.publications "
                          "WHERE processing_fingerprint = %s", mark)
        # The gate query names its tables without a schema.
        link.execute("SELECT set_config('search_path', 'public, pg_catalog', true)")
        gates = {} if done else database._gates(link, data)
        running = rows(link, "SELECT id FROM public.ingestion_runs WHERE status = 'running'")
        current = rows(link, "SELECT id, published_at FROM public.publications WHERE is_current")
        invalid = {(r["resource_id"], r["md5"]) for r in rows(
            link, "SELECT resource_id, md5 FROM public.source_snapshots "
                  "WHERE validation_status = 'invalid'")}
    blocked = any((r["resource_id"], r["md5"]) in invalid
                  for r in data.tables["publication_snapshots"])
    if done:
        outcome = "skipped_unchanged"
    elif blocked or not all(g["passed"] for g in gates.values()):
        outcome = "refused"
    else:
        outcome = "publish"
    return {
        "dry_run": True, "would": outcome, "local_publication": data.manifest["publication_id"],
        "processing_fingerprint": mark, "published_at": data.publication["published_at"],
        "payload_row_counts": data.manifest["row_counts"],
        "payload_status_counts": data.manifest.get("status_counts"),
        "database_current_publication": current[0] if current else None,
        "runs_left_running": [r["id"] for r in running], "gate_results": gates,
        "input_snapshot_marked_invalid": blocked}
