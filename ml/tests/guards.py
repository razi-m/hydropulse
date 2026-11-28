"""Audit-hook guards for T-LOCAL (no network) and T-RAW-RO (no writes in raw data).

Limitation: audit hooks see operations made through Python. Writes made by
native extension code are not visible here; the before/after snapshot check in
T-RAW-RO covers the original datasets independently.
"""

import contextlib
import hashlib
import os
import sys
from pathlib import Path

_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
# event -> indexes of the path arguments that the operation modifies
_MODIFYING_EVENTS = {
    "os.remove": (0,), "os.rename": (0, 1), "os.mkdir": (0,), "os.rmdir": (0,),
    "os.truncate": (0,), "os.utime": (0,), "os.chmod": (0,), "os.link": (1,),
    "os.symlink": (1,), "shutil.copyfile": (1,), "shutil.copymode": (1,),
    "shutil.copystat": (1,), "shutil.copytree": (1,), "shutil.move": (0, 1),
    "shutil.rmtree": (0,),
}
_NETWORK_EVENTS = {
    "socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg", "socket.getaddrinfo",
    "socket.gethostbyname", "socket.gethostbyaddr", "urllib.Request", "http.client.connect",
}

_active: list = []
_installed = False


class GuardViolation(RuntimeError):
    pass


def _normal(path) -> str:
    return os.path.normcase(os.path.realpath(os.fsdecode(path)))


def _inside(path: str, directory: str) -> bool:
    return path == directory or path.startswith(directory.rstrip(os.sep) + os.sep)


def _modified_paths(event: str, args: tuple) -> list:
    if event == "open":
        path, mode, flags = args
        writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
            isinstance(flags, int) and flags & _WRITE_FLAGS)
        return [path] if writing else []
    return [args[i] for i in _MODIFYING_EVENTS.get(event, ()) if i < len(args)]


def _hook(event: str, args: tuple) -> None:
    for guard in list(_active):
        guard.check(event, args)


def _install() -> None:
    global _installed
    if not _installed:
        sys.addaudithook(_hook)
        _installed = True


class WriteGuard:
    """Fail on writes inside ``protected``, or outside ``allowed_only`` if given."""

    def __init__(self, protected: Path, allowed_only: Path | None = None):
        self.protected = _normal(protected)
        self.allowed_only = _normal(allowed_only) if allowed_only else None
        self.violations: list[str] = []
        self.writes: list[str] = []

    def check(self, event: str, args: tuple) -> None:
        for raw in _modified_paths(event, args):
            if not isinstance(raw, (str, bytes, os.PathLike)):
                continue  # an already-open file descriptor
            path = _normal(raw)
            if path == _normal(os.devnull):
                continue
            self.writes.append(path)
            outside = self.allowed_only and not _inside(path, self.allowed_only)
            if _inside(path, self.protected) or outside:
                message = f"{event}: {path}"
                self.violations.append(message)
                raise GuardViolation(message)


class NetworkGuard:
    def __init__(self):
        self.violations: list[str] = []

    def check(self, event: str, args: tuple) -> None:
        if event in _NETWORK_EVENTS:
            self.violations.append(event)
            raise GuardViolation(f"network access blocked: {event}")


@contextlib.contextmanager
def active(guard):
    _install()
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    _active.append(guard)
    try:
        yield guard
    finally:
        _active.remove(guard)
        sys.dont_write_bytecode = previous


def snapshot(directory: Path) -> dict:
    """MD5, size and modification time of every file, plus the directory list."""
    result = {}
    for path in sorted(directory.rglob("*")):
        name = path.relative_to(directory).as_posix()
        if path.is_dir():
            result[name + "/"] = None
            continue
        digest = hashlib.md5(usedforsecurity=False)
        with open(path, "rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
        info = path.stat()
        result[name] = (digest.hexdigest(), info.st_size, info.st_mtime_ns)
    return result
