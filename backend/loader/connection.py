"""Open a database connection to this computer only."""

import os

import psycopg
from psycopg.conninfo import conninfo_to_dict

LOOPBACK = {"127.0.0.1": "127.0.0.1", "::1": "::1", "localhost": "127.0.0.1"}


class RefusedTarget(ValueError):
    """The connection target isn't an explicit loopback address."""


def parse(dsn: str) -> dict:
    try:
        return conninfo_to_dict(dsn)
    except psycopg.ProgrammingError:
        # libpq's message can quote the string, which may hold a password.
        raise RefusedTarget("the connection string can't be parsed") from None


def target(dsn: str | None, environ: dict | None = None) -> dict:
    """Connection parameters, pinned to a loopback address.

    ``hostaddr`` is always set, so neither DNS nor ``PGHOSTADDR`` can redirect.
    """
    environ = os.environ if environ is None else environ
    if not dsn:
        raise RefusedTarget("no connection string: use --dsn or HYDROPULSE_LOADER_DSN")
    values = parse(dsn)
    if values.get("service") or environ.get("PGSERVICE"):
        raise RefusedTarget("connection service files aren't allowed")
    host = values.get("host")
    if host not in LOOPBACK:
        raise RefusedTarget("only 127.0.0.1, ::1 or localhost is allowed, named explicitly")
    address = values.get("hostaddr")
    if address is not None and address not in ("127.0.0.1", "::1"):
        raise RefusedTarget("hostaddr must be a loopback address")
    values["hostaddr"] = address or LOOPBACK[host]
    return values


def connect(dsn: str | None) -> psycopg.Connection:
    values = target(dsn)
    values.setdefault("connect_timeout", "10")
    values["client_encoding"] = "utf8"
    link = psycopg.connect(**values, autocommit=True)
    link.execute("SET TimeZone = 'UTC'")
    link.execute("SET search_path = public, pg_catalog")
    return link
