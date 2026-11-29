"""Loader errors and their sanitized form (no local paths, row values or credentials)."""

from pathlib import Path

import psycopg

from ..pipeline.run import sanitise

REPO_ROOT = Path(__file__).resolve().parents[2]


class LoaderError(RuntimeError):
    """The payload or the database can't be used as asked."""


def safe_message(error: BaseException, roots: list) -> str:
    if isinstance(error, psycopg.Error):
        if error.sqlstate is None:
            return f"{type(error).__name__}: database connection or client failure"
        # DETAIL and CONTEXT repeat row values, so only the primary message is kept.
        text = f"{error.sqlstate} {error.diag.message_primary}"
        error = LoaderError(text)
    return sanitise(error, [*roots, REPO_ROOT])
