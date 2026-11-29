"""Load a local publication into a loopback PostgreSQL database.

    python -m backend.loader load [--store DIR] [--publication N] [--force] [--trigger manual]
    python -m backend.loader rollback <database_publication_id> --note TEXT
    python -m backend.loader status

The connection comes from --dsn or HYDROPULSE_LOADER_DSN (host, port, user,
dbname); give the password in PGPASSWORD. No .env file is read for it, and a host
other than 127.0.0.1, ::1 or localhost is refused. Migrations must already be applied.

Exit codes: 0 done, 1 failed, 2 usage or quality gate failed, 3 another run active.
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
from . import connection, database
from .errors import LoaderError, safe_message

DSN_VARIABLE = "HYDROPULSE_LOADER_DSN"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.loader",
                                     description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("load", "rollback", "status"))
    parser.add_argument("publication_id", nargs="?", type=int,
                        help="database publication id (rollback)")
    parser.add_argument("--dsn", help=f"connection string without password; else {DSN_VARIABLE}")
    parser.add_argument("--store", type=Path, default=ml_paths.ARTIFACTS_ROOT / "publications")
    parser.add_argument("--publication", type=int,
                        help="local publication id to load (default: the store's current one)")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--trigger", default="manual", choices=("scheduled", "manual", "initial"))
    parser.add_argument("--note", default="")
    args = parser.parse_args(argv)
    if args.command == "rollback" and args.publication_id is None:
        print("rollback needs a database publication id", file=sys.stderr)
        return database.GATE
    try:
        if args.dsn and "password" in connection.parse(args.dsn):
            raise connection.RefusedTarget("pass the password in PGPASSWORD, not in --dsn")
        with connection.connect(args.dsn or os.environ.get(DSN_VARIABLE)) as link:
            if args.command == "load":
                code, record = database.load(link, args.store, args.publication,
                                             args.force, args.trigger)
            elif args.command == "rollback":
                code, record = database.DONE, database.rollback(
                    link, args.publication_id, args.note)
            else:
                code, record = database.DONE, database.status(link)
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


if __name__ == "__main__":
    raise SystemExit(main())
