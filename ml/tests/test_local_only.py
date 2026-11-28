"""T-LOCAL: local-only processing opens no network or database connection."""

import ast
import json
import socket
import subprocess
import sys
from pathlib import Path

import pytest

import guards
from local_probe_constants import FORBIDDEN_IMPORTS
from synthetic import row, write_csv

TESTS = Path(__file__).resolve().parent
PACKAGE = TESTS.parent / "hydropulse_ml"


def test_network_guard_blocks_connections():
    guard = guards.NetworkGuard()
    with guards.active(guard):
        with pytest.raises(guards.GuardViolation):
            socket.getaddrinfo("example.invalid", 443)
        with socket.socket() as client, pytest.raises(guards.GuardViolation):
            client.connect(("127.0.0.1", 9))
    assert guard.violations == ["socket.getaddrinfo", "socket.connect"]


def test_local_run_in_fresh_process_uses_no_network_or_database(tmp_path):
    write_csv(tmp_path / "raw" / "a.csv", [row(1)])
    completed = subprocess.run(
        [sys.executable, "-B", str(TESTS / "local_probe.py"), str(tmp_path / "raw"),
         str(tmp_path / "artifacts")],
        capture_output=True, text=True, timeout=120, check=True)
    result = json.loads(completed.stdout)
    assert result == {"stations": 1, "violations": [], "forbidden_modules": []}


def test_package_imports_no_network_or_database_library():
    found = []
    for path in PACKAGE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module]
            else:
                continue
            found += [f"{path.name}: {n}" for n in names if n.split(".")[0] in FORBIDDEN_IMPORTS]
    assert found == []
