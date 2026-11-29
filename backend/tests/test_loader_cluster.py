"""Shared disposable-cluster support for the writer and preflight tests (no tests here).

Roles mirror the live project: the owner is not a superuser but may create roles,
and it applies the migrations of the authorized commit and then the database
owner's writer proposal, both byte for byte. Passwords exist only in the cluster.
"""

import hashlib
import os
import secrets
import socket
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest
from psycopg import sql

from backend.loader import catalog, connection
from test_loader_database import PG_BIN, Target

CODEX = Path(os.environ.get(
    "HYDROPULSE_CODEX_DIR", Path(__file__).resolve().parents[3] / "HydroPulse-Codex"))
SCHEMA_COMMIT, WRITER_COMMIT = "1e9c6e9f81454485aa3e173d772ecbf75a234f30", "84a4902"
MIGRATION_NAMES = ("0001_observations.sql", "0002_publications.sql",
                   "0003_station_results.sql", "0004_public_reads.sql")
OWNER, WRITER = "owner_admin", catalog.WRITER_LOGIN


def committed(commit: str, path: str) -> str:
    """A file exactly as committed; a read-only Git command."""
    result = subprocess.run(["git", "-C", str(CODEX), "show", f"{commit}:{path}"],
                            capture_output=True, check=False)
    if result.returncode:
        pytest.skip("the database commits aren't available")
    return result.stdout.decode("utf-8-sig")


def migrations() -> list[str]:
    return [committed(SCHEMA_COMMIT, f"db/migrations/{name}") for name in MIGRATION_NAMES]


class Server:
    def __init__(self, port: int, password: str):
        self.port, self.password, self.made = port, password, 0
        self.passwords = {"test_admin": password, OWNER: secrets.token_urlsafe(30),
                          WRITER: secrets.token_urlsafe(30)}

    def dsn(self, name: str, user: str = WRITER) -> str:
        return (f"host=127.0.0.1 port={self.port} user={user} dbname={name} "
                f"password={self.passwords[user]}")

    def connect(self, name: str = "postgres", user: str = "test_admin"):
        return psycopg.connect(self.dsn(name, user), autocommit=True)

    def new_database(self, template: str = "template_writer") -> str:
        self.made += 1
        name = f"writer_{self.made}"
        with self.connect() as link:
            link.execute(f"CREATE DATABASE {name} TEMPLATE {template} OWNER {OWNER}")
        return name


@contextmanager
def running_server():
    if not (PG_BIN / "initdb.exe").is_file() and not (PG_BIN / "initdb").is_file():
        pytest.skip("PostgreSQL binaries not found")
    environ = {k: v for k, v in os.environ.items() if not k.upper().startswith("PG")}
    with tempfile.TemporaryDirectory(prefix="hydropulse-loader-pg-") as temp:
        folder = Path(temp)
        data, secret = folder / "cluster", folder / "bootstrap"
        password = secrets.token_urlsafe(36)
        secret.write_text(password, encoding="ascii")

        def tool(name, *args):
            with open(folder / "tools.log", "a") as log:
                subprocess.run([str(PG_BIN / name), *map(str, args)], env=environ, check=True,
                               stdin=subprocess.DEVNULL, stdout=log, stderr=log)

        tool("initdb", "-D", data, "-U", "test_admin", "-A", "scram-sha-256",
             "--pwfile", secret, "--no-locale", "--encoding=UTF8")
        secret.unlink()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        tool("pg_ctl", "-D", data, "-l", folder / "server.log", "-w", "start",
             "-o", f"-h 127.0.0.1 -p {port}")
        try:
            yield Server(port, password)
        finally:
            tool("pg_ctl", "-D", data, "-w", "stop", "-m", "fast")


def prepare(server: Server, writer: bool = True) -> None:
    """``template_schema`` holds the migrations; ``template_writer`` adds the proposal."""
    with server.connect() as link:
        for role in ("anon", "authenticated"):
            link.execute(f"CREATE ROLE {role}")
        link.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER CREATEROLE CREATEDB "
                             "PASSWORD {}").format(sql.Identifier(OWNER),
                                                   sql.Literal(server.passwords[OWNER])))
        link.execute(f"CREATE DATABASE template_schema OWNER {OWNER}")
    with server.connect("template_schema", OWNER) as link:
        for text in migrations():
            link.execute(text)
    if not writer:
        return
    with server.connect() as link:
        link.execute(f"CREATE DATABASE template_writer TEMPLATE template_schema OWNER {OWNER}")
    with server.connect("template_writer", OWNER) as link:
        link.execute(committed(WRITER_COMMIT, "db/proposals/production_writer.sql"))
        link.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(
            sql.Identifier(WRITER), sql.Literal(server.passwords[WRITER])))


class WriterTarget(Target):
    """A fresh database on which the loader runs as the writer login."""

    def __init__(self, server: Server, root: Path):
        super().__init__(server, root)

    def link(self):
        return connection.connect(self.cluster.dsn(self.name, WRITER))

    def writer(self):
        return self.cluster.connect(self.name, WRITER)

    def owner(self):
        return self.cluster.connect(self.name, OWNER)


def refusals(link) -> list[str]:
    with catalog.read_only(link):
        return catalog.publication_refusals(link)




def reference(server: Server) -> dict:
    """The fingerprint file, rebuilt from a prepared cluster."""
    def read(name):
        with server.connect(name) as link, catalog.read_only(link):
            return catalog.fingerprint(link), link.info.server_version

    schema, version = read("template_schema")
    with_writer, _ = read("template_writer")
    assert with_writer["base"] == schema["base"], "the writer proposal changes the base"
    return {
        "commit": SCHEMA_COMMIT, "writer_commit": WRITER_COMMIT,
        "generated_on_server_version": version,
        "migrations_sha256": {name: hashlib.sha256(text.encode("utf-8")).hexdigest()
                              for name, text in zip(MIGRATION_NAMES, migrations())},
        "base": schema["base"], "writer": with_writer["writer"]}
