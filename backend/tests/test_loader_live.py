"""Live mode: every refusal, and an end-to-end run over local verified TLS.

No test contacts a remote host. Certificates and passwords here are throwaway.
"""

import base64
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import psycopg
import pytest

from backend.loader import __main__ as cli, connection, database, live

REF = "abcdefghijklmnopqrst"
SECRET = "s3cret-value-never-printed"
POOLER = "aws-0-example-1.pooler.supabase.com"
GOOD = (f"postgresql://hydropulse_producer.{REF}:{SECRET}@{POOLER}:5432/postgres")


def pem(data: bytes) -> str:
    return ("-----BEGIN CERTIFICATE-----\n" + base64.encodebytes(data).decode()
            + "-----END CERTIFICATE-----\n")


@pytest.fixture
def root(tmp_path, monkeypatch):
    data = b"not a real certificate"
    monkeypatch.setitem(live.TRUSTED_ROOTS, hashlib.sha256(data).hexdigest(), "test root")
    path = tmp_path / "root.crt"
    path.write_text(pem(data), encoding="ascii")
    return path


def refused(dsn, root, ref=REF, environ=None) -> str:
    with pytest.raises(connection.RefusedTarget) as caught:
        live.target(dsn, ref, root, environ or {})
    message = str(caught.value)
    assert SECRET not in message and f"hydropulse_producer.{REF}" not in message
    return message


@pytest.mark.parametrize("dsn, kind", [
    (GOOD, "session pooler"),
    (GOOD + "?sslmode=verify-full", "session pooler"),
    (f"postgresql://hydropulse_producer:{SECRET}@db.{REF}.supabase.co/postgres", "direct")])
def test_expected_project_is_accepted_with_forced_verification(root, dsn, kind):
    found = live.target(dsn, REF, root, {})
    assert found.kind == kind
    assert found.values["sslmode"] == "verify-full"
    assert found.values["gssencmode"] == "disable"
    assert found.values["ssl_min_protocol_version"] == "TLSv1.2"
    assert found.values["sslrootcert"] == str(root.resolve())
    assert SECRET not in repr(found) and SECRET not in json.dumps(found.describe())


@pytest.mark.parametrize("mode", ["disable", "allow", "prefer", "require", "verify-ca"])
def test_weaker_sslmode_is_refused(root, mode):
    assert "verify-full" in refused(f"{GOOD}?sslmode={mode}", root)


@pytest.mark.parametrize("ref", [None, "", "short", "ABCDEFGHIJKLMNOPQRST",
                                 "zzzzzzzzzzzzzzzzzzzz"])
def test_wrong_or_missing_project_ref_is_refused(root, ref):
    refused(GOOD, root, ref=ref)


@pytest.mark.parametrize("host", [
    "127.0.0.1", "localhost", "db.example.com", "pooler.supabase.com.evil.example",
    f"{POOLER}.evil.example", "evil.example/pooler.supabase.com",
    "db.zzzzzzzzzzzzzzzzzzzz.supabase.co", f"{POOLER},evil.example"])
def test_other_hosts_are_refused(root, host):
    refused(f"host={host} user=hydropulse_producer.{REF} password={SECRET}", root)


@pytest.mark.parametrize("user", [
    "hydropulse_producer", "postgres.zzzzzzzzzzzzzzzzzzzz", f".{REF}", f"a.{REF}.x", ""])
def test_pooler_user_must_name_the_project(root, user):
    assert "expected project" in refused(
        f"host={POOLER} user='{user}' password={SECRET}", root)


@pytest.mark.parametrize("addition", [
    "hostaddr=10.0.0.5", "options=-csearch_path=x", "service=x", "sslrootcert=system",
    "sslcert=x", "gssencmode=require", "channel_binding=disable", "sslcertmode=disable",
    "passfile=x", "target_session_attrs=any", "require_auth=none",
    "ssl_min_protocol_version=TLSv1"])
def test_extra_connection_fields_are_refused(root, addition):
    text = f"host={POOLER} user=p.{REF} password={SECRET} {addition}"
    assert "aren't allowed" in refused(text, root)


@pytest.mark.parametrize("addition", ["port=6543", "port=5433", "port=5432,6543",
                                      "dbname=other"])
def test_transaction_pooler_and_other_databases_are_refused(root, addition):
    refused(f"host={POOLER} user=p.{REF} password={SECRET} {addition}", root)


@pytest.mark.parametrize("name", live.BLOCKED_ENVIRONMENT)
def test_libpq_environment_overrides_are_refused(root, name):
    assert name in refused(GOOD, root, environ={name: "x"})


def test_missing_string_password_or_unparsable_input_is_refused(root):
    refused(None, root)
    refused("not a dsn =", root)
    refused(f"postgresql://p.{REF}@{POOLER}/postgres", root)
    assert live.target(f"postgresql://p.{REF}@{POOLER}/postgres", REF, root,
                       {"PGPASSWORD": SECRET}).kind == "session pooler"


@pytest.mark.parametrize("content", [
    None, "", "not a certificate",
    pem(b"some other root"),
    pem(b"not a real certificate") + pem(b"an added root"),
    pem(b"not a real certificate") + "-----BEGIN PRIVATE KEY-----\nAAAA\n"
    "-----END PRIVATE KEY-----\n",
    "-----BEGIN CERTIFICATE-----\n!!!\n-----END CERTIFICATE-----\n"])
def test_unpinned_or_malformed_root_files_are_refused(root, tmp_path, content):
    if content is None:
        refused(GOOD, None)
        refused(GOOD, tmp_path / "absent.crt")
        return
    other = tmp_path / "other.crt"
    other.write_text(content, encoding="ascii")
    refused(GOOD, other)


def test_env_file_is_read_without_export_or_echo(tmp_path, monkeypatch):
    path = tmp_path / ".env.writer"
    path.write_text(f'# note\nOTHER=1\nexport HYDROPULSE_LIVE_DSN="{GOOD}"\n', encoding="utf-8")
    assert live.read_variable(path, live.DSN_VARIABLE) == GOOD
    assert live.DSN_VARIABLE not in os.environ
    for text in ("", "HYDROPULSE_LIVE_DSN=\n", f"HYDROPULSE_LIVE_DSN={SECRET}\n" * 2):
        path.write_text(text, encoding="utf-8")
        with pytest.raises(connection.RefusedTarget) as caught:
            live.read_variable(path, live.DSN_VARIABLE)
        assert SECRET not in str(caught.value)
    with pytest.raises(connection.RefusedTarget):
        live.read_variable(tmp_path / "absent", live.DSN_VARIABLE)


@pytest.mark.parametrize("arguments", [
    ["status", "--project-ref", REF],
    ["status", "--sslrootcert", "x"],
    ["load", "--env-file", "x"],
    ["status", "--dry-run"],
    ["status", "--live"],
    ["load", "--live", "--project-ref", REF],
    ["load", "--live", "--dsn", GOOD, "--project-ref", REF],
    ["load", "--live", "--env-file", "absent", "--project-ref", REF]])
def test_command_line_refuses_without_connecting(monkeypatch, capsys, root, arguments):
    def never(*args, **kwargs):
        raise AssertionError("a connection was attempted")

    monkeypatch.setattr(psycopg, "connect", never)
    monkeypatch.delenv(live.DSN_VARIABLE, raising=False)
    assert cli.main(arguments) == database.GATE
    assert SECRET not in "".join(capsys.readouterr())


def test_abbreviated_live_flag_is_not_accepted(capsys):
    with pytest.raises(SystemExit):
        cli.main(["status", "--liv"])


def test_a_live_string_is_refused_in_local_mode(monkeypatch, capsys):
    monkeypatch.setenv(cli.DSN_VARIABLE, f"host={POOLER} user=p.{REF}")
    assert cli.main(["load"]) == database.GATE
    assert "127.0.0.1" in capsys.readouterr().err


@pytest.mark.parametrize("libpq, meaning", [
    (f'connection to server at "{POOLER}" failed: SSL error: certificate verify failed',
     "TLS certificate verification failed"),
    (f'server certificate for "x" does not match host name "{POOLER}"', "host name"),
    (f'FATAL: password authentication failed for user "p.{REF}"', "authentication failed"),
    (f"something unexpected with {SECRET}", "the connection failed")])
def test_connection_errors_never_repeat_libpq_text(root, monkeypatch, libpq, meaning):
    def fail(*args, **kwargs):
        raise psycopg.OperationalError(libpq)

    monkeypatch.setattr(psycopg, "connect", fail)
    with pytest.raises(connection.RefusedTarget) as caught:
        live.connect(live.target(GOOD, REF, root, {}), read_only=True)
    text = str(caught.value)
    assert meaning in text
    assert SECRET not in text and REF not in text and POOLER not in text
    assert caught.value.__cause__ is None and caught.value.__suppress_context__


def test_unexpected_live_errors_print_only_their_type(monkeypatch, capsys, root):
    def boom(args):
        raise ValueError(SECRET)

    monkeypatch.setattr(cli, "_live_target", boom)
    assert cli.main(["status", "--live"]) == database.FAILED
    assert capsys.readouterr().err.strip() == "unexpected ValueError"


class Unencrypted:
    class pgconn:
        ssl_in_use = False
    closed = False

    def close(self):
        self.closed = True


def test_a_connection_without_tls_is_closed_and_refused(root, monkeypatch):
    made = Unencrypted()
    monkeypatch.setattr(psycopg, "connect", lambda **kwargs: made)
    with pytest.raises(connection.RefusedTarget, match="TLS"):
        live.connect(live.target(GOOD, REF, root, {}), read_only=False)
    assert made.closed


# -- end to end over local TLS ---------------------------------------------------
def openssl() -> str:
    found = shutil.which("openssl") or r"C:\Program Files\Git\usr\bin\openssl.exe"
    if not Path(found).is_file():
        pytest.skip("openssl isn't available")
    return found


def certificates(folder: Path) -> tuple[Path, Path, Path, Path]:
    tool = openssl()

    def run(*args):
        subprocess.run([tool, *map(str, args)], check=True, capture_output=True,
                       cwd=folder, env={**os.environ, "MSYS_NO_PATHCONV": "1"})

    for name in ("ca", "wrong"):
        run("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
            "-subj", f"/CN={name}", "-keyout", f"{name}.key", "-out", f"{name}.crt")
    run("req", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=localhost",
        "-keyout", "server.key", "-out", "server.csr")
    (folder / "san.ext").write_text("subjectAltName=DNS:localhost\n", encoding="ascii")
    run("x509", "-req", "-in", "server.csr", "-CA", "ca.crt", "-CAkey", "ca.key",
        "-CAcreateserial", "-days", "1", "-extfile", "san.ext", "-out", "server.crt")
    return tuple(folder / n for n in ("ca.crt", "wrong.crt", "server.crt", "server.key"))


@pytest.fixture(scope="module")
def tls(tmp_path_factory):
    from psycopg import sql
    from test_loader_cluster import prepare, running_server
    folder = tmp_path_factory.mktemp("tls")
    ca, wrong, certificate, key = certificates(folder)
    with running_server() as server:
        prepare(server)
        with server.connect() as link:
            for name, value in (("ssl_cert_file", certificate), ("ssl_key_file", key),
                                ("ssl", "on")):
                link.execute(sql.SQL("ALTER SYSTEM SET {} = {}").format(
                    sql.Identifier(name),
                    sql.Literal(value.as_posix() if isinstance(value, Path) else value)))
            link.execute("SELECT pg_reload_conf()")
        yield server, ca, wrong


class LiveStandIn:
    """A live-shaped target pointing at the local TLS cluster."""

    def __init__(self, tls, root: Path, tmp_path: Path):
        from test_loader_cluster import WriterTarget
        self.server, self.ca, self.wrong = tls
        self.target = WriterTarget(self.server, tmp_path)

    def where(self, user="hydropulse_producer", rootcert=None, host="localhost"):
        values = {"host": host, "hostaddr": "127.0.0.1", "port": str(self.server.port),
                  "user": user, "password": self.server.passwords[user],
                  "dbname": self.target.name, "sslmode": "verify-full",
                  "sslrootcert": str(rootcert or self.ca), "gssencmode": "disable"}
        mark = next(iter(live.TRUSTED_ROOTS))
        return live.Target(values, REF, "local stand-in", mark)


@pytest.fixture
def stand_in(tls, tmp_path):
    return LiveStandIn(tls, tmp_path, tmp_path)


def test_verified_tls_connects_and_wrong_root_or_name_fails(stand_in):
    link = live.connect(stand_in.where(), read_only=False)
    assert link.pgconn.ssl_in_use
    live.release(link)
    assert link.closed
    with pytest.raises(connection.RefusedTarget, match="certificate verification failed"):
        live.connect(stand_in.where(rootcert=stand_in.wrong), read_only=True)
    with pytest.raises(connection.RefusedTarget, match="host name"):
        live.connect(stand_in.where(host="other.invalid"), read_only=True)


def test_read_only_session_cannot_write(stand_in):
    link = live.connect(stand_in.where(user="owner_admin"), read_only=True)
    try:
        assert link.execute("SHOW default_transaction_read_only").fetchone()[0] == "on"
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            link.execute("CREATE TABLE public.mine (x int)")
    finally:
        live.release(link)


def run_cli(monkeypatch, capsys, stand_in, user, *arguments):
    monkeypatch.setattr(cli, "_live_target", lambda args: stand_in.where(user=user))
    code = cli.main([*arguments, "--live"])
    out, err = capsys.readouterr()
    assert stand_in.server.passwords[user] not in out + err
    return code, out, err


@pytest.mark.parametrize("user", ["owner_admin", "test_admin"])
def test_live_publication_refuses_administrators(stand_in, monkeypatch, capsys, user):
    target = stand_in.target
    target.publish()
    root = str(target.world.store.root)
    for arguments in (["load", "--store", root], ["rollback", "1", "--note", "x"]):
        code, _, err = run_cli(monkeypatch, capsys, stand_in, user, *arguments)
        assert code == database.GATE and "administrator" in err
    assert set(target.counts().values()) == {0} and target.runs() == []
    code, out, _ = run_cli(monkeypatch, capsys, stand_in, user,
                           "load", "--dry-run", "--store", root)
    assert code == database.GATE and "administrator" in out
    assert target.runs() == []


def test_live_dry_run_load_verify_and_replay_as_writer(stand_in, monkeypatch, capsys):
    target = stand_in.target
    target.publish()
    root = str(target.world.store.root)
    writer = "hydropulse_producer"
    code, out, _ = run_cli(monkeypatch, capsys, stand_in, writer, "preflight")
    report = json.loads(out)
    assert code == 0 and report["verdict"]["may_publish_with_this_connection"], report["verdict"]
    code, out, _ = run_cli(monkeypatch, capsys, stand_in, writer,
                           "load", "--dry-run", "--store", root)
    assert code == 0 and json.loads(out)["would"] == "publish"
    assert set(target.counts().values()) == {0} and target.runs() == []
    code, out, _ = run_cli(monkeypatch, capsys, stand_in, writer,
                           "load", "--store", root, "--trigger", "initial")
    assert code == 0 and json.loads(out)["status"] == "succeeded"
    code, out, _ = run_cli(monkeypatch, capsys, stand_in, writer, "verify", "--store", root)
    assert code == 0 and json.loads(out)["matches"]
    code, out, _ = run_cli(monkeypatch, capsys, stand_in, writer, "load", "--store", root)
    assert code == 0 and json.loads(out)["status"] == "skipped_unchanged"
    code, _, err = run_cli(monkeypatch, capsys, stand_in, writer,
                           "rollback", "1", "--note", "x")
    assert code == database.FAILED and "already current" in err


def test_live_publication_refuses_a_changed_schema(stand_in, monkeypatch, capsys):
    target = stand_in.target
    target.publish()
    target.execute("ALTER TABLE public.stations DISABLE ROW LEVEL SECURITY")
    code, _, err = run_cli(monkeypatch, capsys, stand_in, "hydropulse_producer",
                           "load", "--store", str(target.world.store.root))
    assert code == database.GATE and "schema differs" in err
    assert target.runs() == []
