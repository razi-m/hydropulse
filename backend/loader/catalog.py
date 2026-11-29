"""Read the database catalog: schema fingerprint, privileges and role checks.

Every statement here is a SELECT. Call inside ``read_only`` so that definitions
are printed with the same search path everywhere.

A fingerprint is a flat ``{item: value}`` map. ``base`` describes what the four
agreed migrations create in ``public``, with effective privileges of ``public``,
``anon`` and ``authenticated``. ``writer`` describes what the writer proposal
adds. Owners and grants to other roles aren't part of it.
"""

import contextlib
import hashlib
import json
from pathlib import Path

REFERENCE = Path(__file__).with_name("schema_1e9c6e9.json")
WRITER_GROUP, WRITER_LOGIN = "hydropulse_writer", "hydropulse_producer"
BROWSER_ROLES = ("public", "anon", "authenticated")
ATTRIBUTES = ("rolsuper", "rolbypassrls", "rolcreaterole", "rolcreatedb", "rolreplication")
SYSTEM = r"n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'"
_OWN = ("NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = '{kind}'::regclass "
        "AND d.objid = {oid} AND d.deptype = 'e')")


@contextlib.contextmanager
def read_only(link):
    """A READ ONLY snapshot that is always rolled back."""
    link.execute("BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    try:
        link.execute("SELECT set_config('search_path', 'pg_catalog', true)")
        yield link
    finally:
        if not link.closed and not link.broken:
            link.execute("ROLLBACK")


def rows(link, query: str, *values) -> list[dict]:
    with link.cursor() as cursor:
        cursor.execute(query, list(values) or None)
        names = [column.name for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


def role_exists(link, name: str) -> bool:
    return bool(rows(link, "SELECT 1 AS x FROM pg_roles WHERE rolname = %s", name))


def _table_privileges(link) -> list[str]:
    names = ["SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER"]
    return names + (["MAINTAIN"] if link.info.server_version >= 170000 else [])


def privileges(link, role: str, schema: str = "public") -> dict:
    """Effective privileges of one role (or ``public``) on a schema's own objects."""
    found: dict = {}

    def add(item: str, value: str):
        found.setdefault(f"grant {role} {item}", []).append(value)

    for r in rows(link, """SELECT p AS priv FROM unnest(ARRAY['USAGE','CREATE']) p
            WHERE has_schema_privilege(%s::name, %s::text, p)""", role, schema):
        add(f"schema {schema}", r["priv"])
    own = _OWN.format(kind="pg_class", oid="c.oid")
    for r in rows(link, f"""SELECT c.relname AS name, p AS priv FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace, unnest(%s::text[]) p
            WHERE n.nspname = %s AND c.relkind IN ('r','p','v','m','f') AND {own}
              AND has_table_privilege(%s::name, c.oid, p)""",
                  _table_privileges(link), schema, role):
        add(f"table {r['name']}", r["priv"])
    for r in rows(link, f"""SELECT c.relname AS name, a.attname AS col, p AS priv FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped,
            unnest(ARRAY['SELECT','INSERT','UPDATE','REFERENCES']) p
            WHERE n.nspname = %s AND c.relkind IN ('r','p','v','m','f') AND {own}
              AND has_column_privilege(%s::name, c.oid, a.attnum, p)
              AND NOT has_table_privilege(%s::name, c.oid, p)""", schema, role, role):
        add(f"column {r['name']}.{r['col']}", r["priv"])
    # CASE keeps the planner from asking about relations that aren't sequences.
    for r in rows(link, f"""SELECT c.relname AS name, p AS priv FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace,
            unnest(ARRAY['USAGE','SELECT','UPDATE']) p
            WHERE n.nspname = %s AND c.relkind = 'S' AND {own}
              AND CASE WHEN c.relkind = 'S'
                  THEN has_sequence_privilege(%s::name, c.oid, p) END""", schema, role):
        add(f"sequence {r['name']}", r["priv"])
    for r in rows(link, f"""SELECT p.proname AS name,
              pg_get_function_identity_arguments(p.oid) AS args FROM pg_proc p
            JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = %s AND {_OWN.format(kind="pg_proc", oid="p.oid")}
              AND has_function_privilege(%s::name, p.oid, 'EXECUTE')""", schema, role):
        add(f"function {r['name']}({r['args']})", "EXECUTE")
    return {key: sorted(value) for key, value in found.items()}


def structure(link) -> dict:
    """Relations, columns, constraints, indexes, triggers, policies, views, functions."""
    found: dict = {}
    own = _OWN.format(kind="pg_class", oid="c.oid")
    where = f"n.nspname = 'public' AND {own}"
    base = "pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
    for r in rows(link, f"""SELECT c.relname, c.relkind::text AS kind, c.relrowsecurity,
            c.relforcerowsecurity, c.reloptions FROM {base}
            WHERE {where} AND c.relkind IN ('r','p','v','m','f','S')"""):
        found[f"relation {r['relname']}"] = {
            "kind": r["kind"], "rls": r["relrowsecurity"], "force_rls": r["relforcerowsecurity"],
            "options": sorted(r["reloptions"] or [])}
        if r["kind"] in ("v", "m"):
            found[f"view {r['relname']}"] = rows(link, """SELECT
                pg_get_viewdef(format('public.%%I', %s::text)::regclass, true) AS d""",
                                                 r["relname"])[0]["d"]
    for r in rows(link, f"""SELECT c.relname, a.attname, a.attnum,
            format_type(a.atttypid, a.atttypmod) AS type, a.attnotnull,
            a.attidentity::text AS identity, a.attgenerated::text AS generated,
            pg_get_expr(d.adbin, d.adrelid) AS expression
            FROM {base} JOIN pg_attribute a ON a.attrelid = c.oid
            LEFT JOIN pg_attrdef d ON d.adrelid = c.oid AND d.adnum = a.attnum
            WHERE {where} AND c.relkind IN ('r','p','v','m','f')
              AND a.attnum > 0 AND NOT a.attisdropped"""):
        found[f"column {r['relname']}.{r['attname']}"] = {
            "type": r["type"], "not_null": r["attnotnull"], "identity": r["identity"],
            "generated": r["generated"], "default": r["expression"]}
    # NOT NULL constraints are catalogued from PostgreSQL 18; attnotnull covers them.
    for r in rows(link, f"""SELECT c.relname, k.conname, k.condeferrable, k.condeferred,
            k.convalidated, pg_get_constraintdef(k.oid, true) AS d
            FROM {base} JOIN pg_constraint k ON k.conrelid = c.oid
            WHERE {where} AND k.contype <> 'n'"""):
        found[f"constraint {r['relname']}.{r['conname']}"] = {
            "definition": r["d"], "deferrable": r["condeferrable"],
            "deferred": r["condeferred"], "validated": r["convalidated"]}
    for r in rows(link, f"""SELECT c.relname, i.relname AS index, x.indisvalid,
            pg_get_indexdef(x.indexrelid) AS d FROM {base}
            JOIN pg_index x ON x.indrelid = c.oid JOIN pg_class i ON i.oid = x.indexrelid
            WHERE {where}"""):
        found[f"index {r['relname']}.{r['index']}"] = {"definition": r["d"],
                                                       "valid": r["indisvalid"]}
    for r in rows(link, f"""SELECT c.relname, t.tgname, t.tgenabled::text AS enabled,
            pg_get_triggerdef(t.oid, true) AS d FROM {base}
            JOIN pg_trigger t ON t.tgrelid = c.oid WHERE {where} AND NOT t.tgisinternal"""):
        found[f"trigger {r['relname']}.{r['tgname']}"] = {"definition": r["d"],
                                                          "enabled": r["enabled"]}
    for r in rows(link, """SELECT tablename, policyname, permissive, roles::text[] AS roles,
            cmd, qual, with_check FROM pg_policies WHERE schemaname = 'public'"""):
        found[f"policy {r['tablename']}.{r['policyname']}"] = {
            "permissive": r["permissive"], "roles": sorted(r["roles"]), "command": r["cmd"],
            "using": r["qual"], "check": r["with_check"]}
    for r in rows(link, f"""SELECT p.proname, pg_get_function_identity_arguments(p.oid) AS args,
            pg_get_function_result(p.oid) AS result, l.lanname, p.provolatile::text AS volatility,
            p.prosecdef, p.proconfig, replace(p.prosrc, chr(13), '') AS body
            FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
            JOIN pg_language l ON l.oid = p.prolang
            WHERE n.nspname = 'public' AND {_OWN.format(kind="pg_proc", oid="p.oid")}"""):
        found[f"function {r['proname']}({r['args']})"] = {
            "result": r["result"], "language": r["lanname"], "volatility": r["volatility"],
            "security_definer": r["prosecdef"], "config": sorted(r["proconfig"] or []),
            "body_sha256": hashlib.sha256(r["body"].encode("utf-8")).hexdigest()}
    return found


def _is_writer_policy(value) -> bool:
    return isinstance(value, dict) and value.get("roles") == [WRITER_GROUP]


def fingerprint(link) -> dict:
    """``{"base": ..., "writer": ... or None}`` for this database."""
    found = structure(link)
    writer_policies = {k: v for k, v in found.items()
                       if k.startswith("policy ") and _is_writer_policy(v)}
    base = {k: v for k, v in found.items() if k not in writer_policies}
    for role in BROWSER_ROLES:
        if role == "public" or role_exists(link, role):
            base.update(privileges(link, role))
    writer = None
    if role_exists(link, WRITER_GROUP) or writer_policies:
        writer = dict(writer_policies)
        for role in (WRITER_GROUP, WRITER_LOGIN):
            if role_exists(link, role):
                writer.update(privileges(link, role))
                writer[f"role {role}"] = _role_facts(link, role)
    return {"base": base, "writer": writer}


def _role_facts(link, role: str) -> dict:
    facts = rows(link, f"""SELECT {', '.join(ATTRIBUTES)}, rolinherit, rolcanlogin
        FROM pg_roles WHERE rolname = %s""", role)[0]
    facts["member_of"] = sorted(r["name"] for r in rows(link, """SELECT g.rolname AS name
        FROM pg_auth_members m JOIN pg_roles g ON g.oid = m.roleid
        JOIN pg_roles u ON u.oid = m.member WHERE u.rolname = %s""", role))
    return facts


def _objects(items: dict) -> set:
    """Names of relations and functions that a fingerprint describes."""
    return {k.split(" ", 1)[1] for k in items if k.startswith(("relation ", "function "))}


def _subject(item: str) -> str | None:
    """The relation or function an item belongs to; None for schema-level items."""
    words = item.split(" ")
    if words[0] == "grant":
        kind, rest = words[2], " ".join(words[3:])
        if kind in ("schema", "database"):
            return None
        return rest.split(".")[0] if kind == "column" else rest
    rest = " ".join(words[1:])
    if words[0] == "function":
        return rest
    return rest.split(".")[0]


def compare(expected: dict, actual: dict) -> dict:
    """Differences about the expected objects; other objects are listed apart."""
    known = _objects(expected)
    out = {"missing": [], "changed": [], "unexpected": [], "other_objects": []}
    other = set()
    for key in sorted(expected.keys() | actual.keys()):
        if key not in actual:
            out["missing"].append(key)
        elif key not in expected:
            subject = _subject(key)
            if subject is not None and subject not in known:
                other.add(subject)
            else:
                out["unexpected"].append({"item": key, "actual": actual[key]})
        elif expected[key] != actual[key]:
            out["changed"].append({"item": key, "expected": expected[key],
                                   "actual": actual[key]})
    out["other_objects"] = sorted(other)
    out["matches"] = not (out["missing"] or out["changed"] or out["unexpected"])
    return out


def compare_writer(reference: dict, actual: dict | None) -> dict:
    """Strict: any further privilege or writer policy counts, on any relation.

    Only ``EXECUTE`` on functions outside the migrations is left out, since
    ``PUBLIC`` gives it; definer functions among them are checked separately.
    """
    ours = _objects(reference["base"])

    def relevant(key):
        subject = _subject(key)
        return not (" function " in key and subject not in ours)

    kept = {k: v for k, v in (actual or {}).items() if relevant(k)}
    result = compare(reference["writer"], kept)
    result["unexpected"] += [{"item": f"{name}", "actual": "privilege on another object"}
                             for name in result.pop("other_objects")]
    result["matches"] = not (result["missing"] or result["changed"] or result["unexpected"])
    return result


def definer_functions(link, role: str, ours: set) -> list[str]:
    """Other SECURITY DEFINER functions in ``public`` that the role may call."""
    return [r["name"] for r in rows(link, f"""SELECT p.proname || '(' ||
          pg_get_function_identity_arguments(p.oid) || ')' AS name
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.prosecdef
          AND p.prorettype NOT IN ('trigger'::regtype, 'event_trigger'::regtype)
          AND has_function_privilege(%s::name, p.oid, 'EXECUTE') ORDER BY 1""", role)
            if r["name"] not in ours]


def load_reference(path: Path = REFERENCE) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# -- roles ---------------------------------------------------------------------
def role_report(link) -> dict:
    """The connected role: attributes, memberships, ownership and creation rights."""
    me = rows(link, """SELECT current_user::text AS current, session_user::text AS session""")[0]
    attributes = rows(link, f"""SELECT {', '.join(ATTRIBUTES)}, rolcanlogin, rolinherit
        FROM pg_roles WHERE rolname = current_user""")[0]
    memberships = rows(link, f"""SELECT rolname::text AS name, {', '.join(ATTRIBUTES)}
        FROM pg_roles WHERE rolname <> current_user
          AND pg_has_role(current_user, oid, 'MEMBER') ORDER BY 1""")
    owned = rows(link, f"""
        WITH mine AS (SELECT oid FROM pg_roles WHERE pg_has_role(current_user, oid, 'MEMBER'))
        SELECT
          (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE {SYSTEM} AND c.relowner IN (SELECT oid FROM mine)) AS relations,
          (SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE {SYSTEM} AND p.proowner IN (SELECT oid FROM mine)) AS functions,
          (SELECT count(*) FROM pg_namespace n
            WHERE {SYSTEM} AND n.nspowner IN (SELECT oid FROM mine)) AS schemas,
          (SELECT count(*) FROM pg_database
            WHERE datname = current_database() AND datdba IN (SELECT oid FROM mine)) AS databases
        """)[0]
    creates = rows(link, f"""SELECT
        has_database_privilege(current_database(), 'CREATE') AS database_create,
        has_database_privilege(current_database(), 'TEMP') AS database_temporary,
        ARRAY(SELECT n.nspname::text FROM pg_namespace n WHERE {SYSTEM}
              AND has_schema_privilege(n.oid, 'CREATE') ORDER BY 1) AS schema_create""")[0]
    return {**me, "attributes": attributes, "member_of": memberships, "owns": owned, **creates}


def writable_elsewhere(link, role: str) -> list[str]:
    """Relations the role can change that aren't the publication tables."""
    return [r["name"] for r in rows(link, f"""
        SELECT n.nspname || '.' || c.relname AS name FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE {SYSTEM} AND n.nspname <> 'public' AND c.relkind IN ('r','p','v','m','f')
          AND has_schema_privilege(%s::name, n.oid, 'USAGE')
          AND (has_table_privilege(%s::name, c.oid, 'INSERT,UPDATE,DELETE,TRUNCATE')
               OR has_any_column_privilege(%s::name, c.oid, 'INSERT,UPDATE'))
        ORDER BY 1""", role, role, role)]


def publication_refusals(link, reference: dict | None = None) -> list[str]:
    """Why this role and schema must not publish. Empty means they may."""
    reference = reference or load_reference()
    report = role_report(link)
    why = []
    if report["current"] != report["session"]:
        why.append("the session switched roles")
    held = {name for name in ATTRIBUTES if report["attributes"][name]}
    for member in report["member_of"]:
        held |= {name for name in ATTRIBUTES if member[name]}
    if held:
        why.append("the role is an administrator, or a member of one: " + ", ".join(sorted(held)))
    if any(report["owns"].values()):
        why.append("the role owns database objects, or is a member of an owner")
    if report["database_create"] or report["schema_create"]:
        why.append("the role can create database objects")
    members = [m["name"] for m in report["member_of"]]
    if report["current"] != WRITER_LOGIN or members != [WRITER_GROUP]:
        why.append(f"publication needs the login {WRITER_LOGIN}, a member of {WRITER_GROUP} only")
    if not report["database_temporary"]:
        why.append("the role can't create temporary tables, which the loader needs")
    if why:
        return why
    found = fingerprint(link)
    base = compare(reference["base"], found["base"])
    if not base["matches"]:
        why.append("the schema differs from the agreed migrations")
    if not compare_writer(reference, found["writer"])["matches"]:
        why.append("the writer's privileges or policies differ from the reviewed proposal")
    if definer_functions(link, WRITER_LOGIN, _objects(reference["base"])):
        why.append("the role can call another SECURITY DEFINER function in public")
    if writable_elsewhere(link, WRITER_LOGIN):
        why.append("the role can change tables outside the publication schema")
    return why
