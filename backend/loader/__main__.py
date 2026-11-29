"""Load a local publication into PostgreSQL: this computer, or the live project.

    python -m backend.loader load [--store DIR] [--publication N] [--force] [--dry-run]
    python -m backend.loader verify [--store DIR] [--publication N]
    python -m backend.loader rollback <database_publication_id> --note TEXT
    python -m backend.loader status
    python -m backend.loader preflight

Local mode (default): the connection comes from --dsn or HYDROPULSE_LOADER_DSN
(host, port, user, dbname); give the password in PGPASSWORD. A host other than
127.0.0.1, ::1 or localhost is refused. Migrations must already be applied.

Live mode: add --live --project-ref REF --sslrootcert FILE. The connection string
comes from --env-file FILE (variable --env-var, default HYDROPULSE_LIVE_DSN) or from
that environment variable, never from the command line. TLS is verify-full against
the pinned root. load and rollback accept only the least-privilege writer role.
preflight, status, verify and --dry-run use a read-only session. See
LIVE_PUBLICATION.txt.

Exit codes: 0 done, 1 failed, 2 refused (usage, target, role, schema or quality
gate), 3 another run active.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from ..pipeline import _ml  # noqa: F401
from hydropulse_ml import config as ml_paths

import psycopg

from ..pipeline.store import LockHeld, StoreError
from . import catalog, connection, database, live, preflight, verify
from .errors import LoaderError, safe_message

DSN_VARIABLE = "HYDROPULSE_LOADER_DSN"
COMMANDS = ("load", "rollback", "status", "verify", "preflight")
LIVE_OPTIONS = ("project_ref", "sslrootcert", "env_file", "env_var")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m backend.loader",
                                     description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("publication_id", nargs="?", type=int,
                        help="database publication id (rollback)")
    parser.add_argument("--dsn", help=f"local connection string without password; else "
                                      f"{DSN_VARIABLE}")
    parser.add_argument("--store", type=Path, default=ml_paths.ARTIFACTS_ROOT / "publications")
    parser.add_argument("--publication", type=int,
                        help="local publication id (default: the store's current one)")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="load: read only, write nothing")
    parser.add_argument("--trigger", default="manual", choices=("scheduled", "manual", "initial"))
    parser.add_argument("--note", default="")
    parser.add_argument("--live", action="store_true", help="the named Supabase project")
    parser.add_argument("--project-ref", help="expected live project reference")
    parser.add_argument("--sslrootcert", help="root certificate file for verify-full")
    parser.add_argument("--env-file", type=Path, help="ignored env file holding the live string")
    parser.add_argument("--env-var", help=f"variable name (default {live.DSN_VARIABLE})")
    return parser


def _live_target(args) -> live.Target:
    if args.dsn:
        raise connection.RefusedTarget("--dsn isn't allowed in live mode")
    name = args.env_var or live.DSN_VARIABLE
    if args.env_file:
        dsn = live.read_variable(args.env_file, name)
    else:
        dsn = os.environ.get(name)
    return live.target(dsn, args.project_ref, args.sslrootcert)


def _refusals(link) -> list[str]:
    with catalog.read_only(link):
        return catalog.publication_refusals(link)


def _run(link, args) -> tuple[int, dict]:
    reads_only = args.dry_run or args.command in ("preflight", "status", "verify")
    if args.live and not reads_only:
        why = _refusals(link)
        if why:
            raise connection.RefusedTarget("refused: " + "; ".join(why))
    if args.command == "preflight":
        record = preflight.run(link)
        return (database.DONE if record["verdict"]["schema_matches"] else database.GATE), record
    if args.command == "verify":
        record = verify.verify(link, args.store, args.publication)
        return (database.DONE if record["matches"] else database.FAILED), record
    if args.command == "load" and args.dry_run:
        record = preflight.dry_run(link, args.store, args.publication)
        record["refusals_for_this_connection"] = _refusals(link) if args.live else []
        refused = record["would"] == "refused" or record["refusals_for_this_connection"]
        return (database.GATE if refused else database.DONE), record
    if args.command == "load":
        return database.load(link, args.store, args.publication, args.force, args.trigger)
    if args.command == "rollback":
        return database.DONE, database.rollback(link, args.publication_id, args.note)
    return database.DONE, database.status(link)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "rollback" and args.publication_id is None:
        print("rollback needs a database publication id", file=sys.stderr)
        return database.GATE
    if args.dry_run and args.command != "load":
        print("--dry-run belongs to load", file=sys.stderr)
        return database.GATE
    if not args.live and any(getattr(args, name) for name in LIVE_OPTIONS):
        print("live options need --live", file=sys.stderr)
        return database.GATE
    try:
        if args.live:
            where = _live_target(args)
            read = args.dry_run or args.command in ("preflight", "status", "verify")
            link = live.connect(where, read_only=read)
            try:
                code, record = _run(link, args)
            finally:
                live.release(link)
            record = {"target": where.describe(), **record}
        else:
            if args.dsn and "password" in connection.parse(args.dsn):
                raise connection.RefusedTarget("pass the password in PGPASSWORD, not in --dsn")
            with connection.connect(args.dsn or os.environ.get(DSN_VARIABLE)) as link:
                code, record = _run(link, args)
        print(json.dumps(record, indent=2, default=str))
        return code
    except connection.RefusedTarget as error:
        print(str(error), file=sys.stderr)
        return database.GATE
    except LockHeld as error:
        print(str(error), file=sys.stderr)
        return database.BUSY
    except (LoaderError, StoreError, psycopg.Error) as error:
        print(safe_message(error, [args.store.resolve()]), file=sys.stderr)
        return database.FAILED
    except Exception as error:  # nothing from a live session may reach a traceback
        if not args.live:
            raise
        print(f"unexpected {type(error).__name__}", file=sys.stderr)
        return database.FAILED


if __name__ == "__main__":
    raise SystemExit(main())
