"""The deliberate live target: one named Supabase project over verified TLS.

Nothing here can weaken verification. The connection string is held in memory
only; no message from this module repeats it, the host user or the password.
"""

import base64
import hashlib
import os
import re
from pathlib import Path

import psycopg

from .connection import RefusedTarget, parse

DSN_VARIABLE = "HYDROPULSE_LIVE_DSN"

# SHA-256 of the DER form. "Supabase Root 2021 CA", valid 2021-04-28 to 2031-04-26,
# from https://supabase-downloads.s3-ap-southeast-1.amazonaws.com/prod/ssl/prod-ca-2021.crt
# (the address Supabase Studio's own configuration names for its download button).
TRUSTED_ROOTS = {
    "807025ad50d4ed219d2c9c7d299c004f824eb00cf7f65afef607d07b72e6cafa": "Supabase Root 2021 CA"}

# The only fields a live connection string may hold.
ALLOWED_FIELDS = frozenset({"host", "port", "user", "password", "dbname", "sslmode",
                            "connect_timeout"})
# libpq reads these and could redirect or reconfigure a connection.
BLOCKED_ENVIRONMENT = (
    "PGHOST", "PGHOSTADDR", "PGPORT", "PGUSER", "PGDATABASE", "PGSERVICE", "PGSERVICEFILE",
    "PGSYSCONFDIR", "PGOPTIONS", "PGSSLMODE", "PGSSLROOTCERT", "PGSSLCERT", "PGSSLKEY",
    "PGSSLCRL", "PGSSLCRLDIR", "PGSSLNEGOTIATION", "PGSSLMINPROTOCOLVERSION",
    "PGSSLMAXPROTOCOLVERSION", "PGREQUIRESSL", "PGGSSENCMODE", "PGSSLCERTMODE")
# Bounds for a writing session, so that a role default can neither cut a load short
# nor let one hang. Any login may set these for itself.
WRITE_SETTINGS = ("SET TimeZone = 'UTC'", "SET search_path = public, pg_catalog",
                  "SET statement_timeout = '10min'", "SET lock_timeout = '30s'",
                  "SET idle_in_transaction_session_timeout = '10min'")
_REF = re.compile(r"[a-z]{20}")
_POOLER = re.compile(r"[a-z0-9-]+\.pooler\.supabase\.com")


class Target:
    """Validated parameters. Its representation never shows them."""

    def __init__(self, values: dict, project_ref: str, kind: str, root: str):
        self.values, self.project_ref, self.kind, self.root_sha256 = (
            values, project_ref, kind, root)

    def __repr__(self) -> str:
        return f"Target(project_ref={self.project_ref!r}, kind={self.kind!r})"

    def describe(self) -> dict:
        return {"project_ref": self.project_ref, "connection": self.kind,
                "sslmode": self.values["sslmode"], "root_certificate_sha256": self.root_sha256,
                "root_certificate_name": TRUSTED_ROOTS[self.root_sha256]}


def read_variable(path: Path, name: str) -> str:
    """One variable of an env file, kept in memory. The file isn't exported."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        raise RefusedTarget("the env file can't be read") from None
    found = []
    for line in text.splitlines():
        match = re.fullmatch(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)", line)
        if match and match.group(1) == name:
            value = match.group(2).strip()
            if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            found.append(value)
    if len(found) != 1 or not found[0]:
        raise RefusedTarget(f"the env file must define {name} exactly once")
    return found[0]


def root_certificate(path: str | Path | None) -> str:
    """The pinned fingerprint of an explicit root certificate file."""
    if not path:
        raise RefusedTarget("live mode needs --sslrootcert naming the root certificate file")
    try:
        text = Path(path).read_text(encoding="ascii")
    except (OSError, UnicodeError):
        raise RefusedTarget("the root certificate file can't be read") from None
    blocks = re.findall(r"-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", text, re.S)
    if not blocks or "PRIVATE KEY" in text or text.count("-----BEGIN") != len(blocks):
        raise RefusedTarget("the root certificate file must hold certificates only")
    try:
        marks = [hashlib.sha256(base64.b64decode("".join(b.split()), validate=True)).hexdigest()
                 for b in blocks]
    except ValueError:
        raise RefusedTarget("the root certificate file is malformed") from None
    if any(mark not in TRUSTED_ROOTS for mark in marks):
        raise RefusedTarget("the root certificate file holds a certificate that isn't the "
                            "pinned Supabase root")
    return marks[0]


def target(dsn: str | None, project_ref: str | None, rootcert: str | Path | None,
           environ: dict | None = None) -> Target:
    environ = os.environ if environ is None else environ
    if not project_ref or not _REF.fullmatch(project_ref):
        raise RefusedTarget("live mode needs --project-ref with the 20-letter project reference")
    blocked = sorted(name for name in BLOCKED_ENVIRONMENT if environ.get(name))
    if blocked:
        raise RefusedTarget("unset these environment variables first: " + ", ".join(blocked))
    if not dsn:
        raise RefusedTarget(f"no live connection string: use --env-file or {DSN_VARIABLE}")
    values = parse(dsn)
    extra = sorted(set(values) - ALLOWED_FIELDS)
    if extra:
        raise RefusedTarget("these connection fields aren't allowed in live mode: "
                            + ", ".join(extra))
    if values.get("sslmode") not in (None, "verify-full"):
        raise RefusedTarget("sslmode must be verify-full; the connection string asks for less")
    host, user = values.get("host") or "", values.get("user") or ""
    if "," in host or "," in str(values.get("port", "")):
        raise RefusedTarget("exactly one host is allowed")
    name, dot, suffix = user.partition(".")
    if _POOLER.fullmatch(host):
        if not (name and suffix == project_ref):
            raise RefusedTarget("the connection's user doesn't name the expected project")
        kind = "session pooler"
    elif host == f"db.{project_ref}.supabase.co":
        if not name or dot:
            raise RefusedTarget("a direct connection takes a plain role name")
        kind = "direct"
    else:
        raise RefusedTarget("the host isn't the expected project's Supabase pooler or database")
    if str(values.get("port", "5432")) != "5432":
        raise RefusedTarget("only port 5432 (session mode) is allowed; the transaction pooler "
                            "can't hold the publication lock")
    if values.get("dbname", "postgres") != "postgres":
        raise RefusedTarget("the database must be postgres")
    if not values.get("password") and not environ.get("PGPASSWORD"):
        raise RefusedTarget("no password in the connection string or PGPASSWORD")
    mark = root_certificate(rootcert)
    values.update(port="5432", dbname="postgres", sslmode="verify-full",
                  sslrootcert=str(Path(rootcert).resolve()), gssencmode="disable",
                  ssl_min_protocol_version="TLSv1.2", client_encoding="utf8",
                  application_name="hydropulse-loader")
    values.setdefault("connect_timeout", "15")
    return Target(values, project_ref, kind, mark)


def classify(text: str) -> str:
    """A fixed description of a connection failure; libpq's text is never repeated."""
    text = text.lower()
    for needle, meaning in (
            ("certificate verify failed", "TLS certificate verification failed"),
            ("does not match host name", "the server certificate doesn't match the host name"),
            ("root certificate file", "the root certificate file can't be used"),
            ("password authentication failed", "authentication failed"),
            ("tenant or user not found", "the pooler doesn't know this project or user"),
            ("does not support ssl", "the server refused TLS"),
            ("could not translate host name", "the host name can't be resolved"),
            ("timeout", "the connection timed out"),
            ("refused", "the connection was refused")):
        if needle in text:
            return meaning
    return "the connection failed"


def connect(where: Target, read_only: bool) -> psycopg.Connection:
    values = dict(where.values)
    if read_only:
        values["options"] = "-c default_transaction_read_only=on"
    try:
        link = psycopg.connect(**values, autocommit=True, prepare_threshold=None)
    except psycopg.Error as error:
        raise RefusedTarget("live connection: " + classify(str(error))) from None
    try:
        if not link.pgconn.ssl_in_use:
            raise RefusedTarget("live connection: TLS isn't in use")
        if read_only:
            # A pooler may drop startup options; then the session setting is made here.
            if link.execute("SHOW default_transaction_read_only").fetchone()[0] != "on":
                link.execute("SET default_transaction_read_only = on")
            if link.execute("SHOW default_transaction_read_only").fetchone()[0] != "on":
                raise RefusedTarget("live connection: the session can't be made read-only")
        else:
            for statement in WRITE_SETTINGS:
                link.execute(statement)
    except BaseException:
        link.close()
        raise
    return link


def release(link: psycopg.Connection) -> None:
    """Undo session settings before a pooled server connection is handed on."""
    try:
        if not link.closed and not link.broken:
            link.execute("RESET ALL")
    except psycopg.Error:
        pass
    finally:
        link.close()
