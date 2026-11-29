"""The loader connects only to this computer; no database is needed for these tests."""

import pytest

from backend.loader import __main__ as cli, connection, database


@pytest.mark.parametrize("dsn", [
    None, "", "dbname=x", "host=db.example.com dbname=x", "host=10.0.0.5",
    "postgresql://u@pooler.example.com:5432/postgres",
    "host=127.0.0.1,db.example.com", "host=localhost hostaddr=10.0.0.5",
    "host=db.example.com hostaddr=127.0.0.1", "host=/var/run/postgresql",
    "host=127.0.0.1 service=remote", "not a dsn =",
])
def test_non_loopback_targets_are_refused(dsn):
    with pytest.raises(connection.RefusedTarget):
        connection.target(dsn, environ={})


def test_service_environment_is_refused():
    with pytest.raises(connection.RefusedTarget):
        connection.target("host=127.0.0.1", environ={"PGSERVICE": "remote"})


@pytest.mark.parametrize("dsn, address", [
    ("host=localhost", "127.0.0.1"), ("host=127.0.0.1 port=5000", "127.0.0.1"),
    ("host=::1", "::1"), ("postgresql://u@localhost:5000/d", "127.0.0.1")])
def test_loopback_targets_are_pinned_to_a_loopback_address(dsn, address):
    # An environment override can't redirect: hostaddr is always set explicitly.
    values = connection.target(dsn, environ={"PGHOSTADDR": "10.0.0.5"})
    assert values["hostaddr"] == address


def test_command_line_refuses_before_connecting(monkeypatch, capsys):
    def never(*args, **kwargs):
        raise AssertionError("a connection was attempted")

    monkeypatch.setattr(connection.psycopg, "connect", never)
    assert cli.main(["status", "--dsn", "host=db.example.com"]) == database.GATE
    assert cli.main(["status", "--dsn", "host=127.0.0.1 password=hunter2"]) == database.GATE
    assert "hunter2" not in capsys.readouterr().err
    monkeypatch.delenv(cli.DSN_VARIABLE, raising=False)
    assert cli.main(["status"]) == database.GATE
    assert cli.main(["rollback"]) == database.GATE
