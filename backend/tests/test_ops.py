"""Operational failure and recovery cases. Loopback server and temporary folders only."""

import errno
import hashlib
import json
import os
import shutil
import ssl
import subprocess
import sys
import urllib.error
from datetime import timedelta
from email.message import Message

import pytest

from backend.pipeline import archive, collect, config, run as pipeline
from backend.pipeline import store as store_module
from backend.pipeline.fetch import Fetcher, FetchError, UrlPolicy
from backend.pipeline.store import Store, StoreError
from test_collect import (BODY, MD5, NOW, Handler, Portal, fetcher, get, resource,  # noqa: F401
                          server)
from test_pipeline import END, ISSUED, network, world  # noqa: F401


def folder(tmp_path):
    return tmp_path / "snap" / "res-1"


def snapshot(tmp_path):
    return folder(tmp_path) / f"20261129_{MD5}.csv"


def part_file(tmp_path, content):
    folder(tmp_path).mkdir(parents=True, exist_ok=True)
    path = folder(tmp_path) / f"{MD5}.part"
    path.write_bytes(content)
    return path


# ------------------------------------------------------------------ resume
def test_checksum_mismatch_after_resume_is_set_aside_and_next_run_recovers(server, tmp_path):
    part = part_file(tmp_path, b"x" * 100)  # a damaged partial file
    with pytest.raises(archive.ArchiveError, match="checksum mismatch"):
        get(tmp_path, resource(server))
    assert Handler.seen == [("/file.csv", "bytes=100-")]
    assert not part.exists() and len(list(folder(tmp_path).glob("*.rejected"))) == 1
    assert not snapshot(tmp_path).exists()
    assert get(tmp_path, resource(server))["md5"] == MD5
    assert Handler.seen[-1][1] is None


def test_complete_partial_file_is_committed_without_a_request(server, tmp_path):
    part_file(tmp_path, BODY)
    assert get(tmp_path, resource(server))["md5"] == MD5
    assert Handler.seen == []


def test_partial_file_of_an_unknown_version_is_not_resumed(server, tmp_path):
    folder(tmp_path).mkdir(parents=True)
    (folder(tmp_path) / "unversioned.part").write_bytes(b"x" * 50)
    res = resource(server, publisher_md5=None, published_size=None, published_modified=None)
    assert get(tmp_path, res)["md5"] == MD5
    assert Handler.seen[0][1] is None


def test_stale_partial_longer_than_the_file_restarts(server, tmp_path, monkeypatch):
    original = Handler.do_GET

    def reject_ranges(self):
        if not self.headers.get("Range"):
            return original(self)
        self.send_response(416)
        self.end_headers()

    monkeypatch.setattr(Handler, "do_GET", reject_ranges)
    part_file(tmp_path, b"x" * (len(BODY) + 10))
    assert get(tmp_path, resource(server))["md5"] == MD5


def test_resume_at_the_wrong_position_discards_the_partial(server, tmp_path, monkeypatch):
    original = Handler.do_GET

    def wrong(self):
        if not self.headers.get("Range"):
            return original(self)
        self.send_response(206)
        self.send_header("Content-Range", f"bytes 0-{len(BODY) - 1}/{len(BODY)}")
        self.send_header("Content-Length", str(len(BODY)))
        self.end_headers()
        self.wfile.write(BODY)

    monkeypatch.setattr(Handler, "do_GET", wrong)
    part_file(tmp_path, BODY[:100])
    assert get(tmp_path, resource(server))["md5"] == MD5


def test_oversize_download_leaves_no_partial(server, tmp_path):
    with pytest.raises(FetchError, match="larger than"):
        get(tmp_path, resource(server), max_bytes=10)
    assert not list(folder(tmp_path).iterdir())


# ------------------------------------------------------------------ disk
def test_disk_full_during_download_is_reported_and_partial_kept(server, tmp_path):
    class Full:
        def download(self, url, part, max_bytes, form=None):
            part.write_bytes(BODY[:100])
            raise OSError(errno.ENOSPC, "No space left on device")

    with pytest.raises(archive.ArchiveError, match="No space left"):
        get(tmp_path, resource(server), fetch=Full())
    assert (folder(tmp_path) / f"{MD5}.part").stat().st_size == 100
    assert get(tmp_path, resource(server))["md5"] == MD5


def test_disk_guard_counts_the_published_size_and_makes_no_request(server, tmp_path,
                                                                   monkeypatch):
    monkeypatch.setattr(archive, "_free_bytes", lambda path: 1000)
    with pytest.raises(archive.ArchiveError, match="disk space"):
        archive.acquire(fetcher(), resource(server), tmp_path / "snap", tmp_path / "m",
                        min_free=1000 - len(BODY) + 1)
    assert Handler.seen == []


# ------------------------------------------------------------------ manifests, integrity
def test_interrupted_manifest_write_is_detected_and_repaired(server, tmp_path, monkeypatch):
    def crash(*args, **kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(archive.os, "fsync", crash)
        with pytest.raises(KeyboardInterrupt):
            get(tmp_path, resource(server))
    path = snapshot(tmp_path)
    assert path.read_bytes() == BODY and not archive.manifest_path(path).exists()
    assert archive.verify(tmp_path / "snap") == [
        {"path": str(path), "ok": False, "problem": "manifest missing"}]
    with pytest.raises(archive.ArchiveError, match="manifest missing"):
        archive.read_manifest(path)
    Handler.seen.clear()
    done = get(tmp_path, resource(server))
    assert done["reused"] and done["acquisition"] == archive.REBUILT and Handler.seen == []
    assert archive.verify(tmp_path / "snap") == [{"path": str(path), "ok": True}]


def test_orphan_without_publisher_checksum_is_repaired_by_a_new_download(server, tmp_path):
    res = resource(server, publisher_md5=None)
    get(tmp_path, res)
    archive.manifest_path(snapshot(tmp_path)).unlink()
    assert get(tmp_path, res)["acquisition"] == archive.REBUILT
    assert all(r["ok"] for r in archive.verify(tmp_path / "snap"))


def test_orphan_with_wrong_content_is_never_adopted(server, tmp_path):
    get(tmp_path, resource(server))
    path = snapshot(tmp_path)
    archive.manifest_path(path).unlink()
    path.write_bytes(b"changed")
    with pytest.raises(archive.ArchiveError, match="damaged"):
        get(tmp_path, resource(server))
    assert path.read_bytes() == b"changed" and not archive.manifest_path(path).exists()


def test_unreadable_manifest_and_missing_snapshot_are_reported(server, tmp_path):
    get(tmp_path, resource(server))
    path = snapshot(tmp_path)
    archive.manifest_path(path).write_text('{"sha2', encoding="utf-8")
    assert archive.verify(tmp_path / "snap")[0]["problem"] == "manifest unreadable"
    with pytest.raises(archive.ArchiveError, match="unreadable"):
        get(tmp_path, resource(server))
    assert archive.manifest_path(path).read_text(encoding="utf-8") == '{"sha2'  # kept
    archive.manifest_path(path).write_text(
        json.dumps({"sha256": hashlib.sha256(BODY).hexdigest()}), encoding="utf-8")
    path.unlink()
    assert archive.verify(tmp_path / "snap") == [{"path": str(path), "ok": False}]
    with pytest.raises(archive.ArchiveError, match="damaged"):
        archive.find_by_resource(tmp_path / "snap", "res-1")


def test_torn_catalog_line_does_not_swallow_the_next_entry(server, tmp_path):
    (tmp_path / "manifests").mkdir()
    (tmp_path / "manifests" / "catalog.jsonl").write_text('{"torn', encoding="utf-8")
    get(tmp_path, resource(server))
    lines = (tmp_path / "manifests" / "catalog.jsonl").read_text("utf-8").splitlines()
    assert len(lines) == 2 and json.loads(lines[1])["md5"] == MD5


def test_interrupted_metadata_write_leaves_nothing_readable(tmp_path, monkeypatch):
    dirs = config.DataDirs(tmp_path / "r", tmp_path / "d", tmp_path / "n", tmp_path / "m")
    with monkeypatch.context() as patch:
        patch.setattr(archive.os, "fsync", lambda fd: (_ for _ in ()).throw(OSError("x")))
        with pytest.raises(OSError):
            collect.save_metadata(dirs, "d", {"a": 1}, now=NOW)
    assert not list((tmp_path / "m" / "metadata").glob("*.json"))
    assert collect.save_metadata(dirs, "d", {"a": 1}, now=NOW).is_file()


# ------------------------------------------------------------------ politeness, TLS
class Failing:
    def __init__(self, error):
        self.error, self.calls = error, 0

    def open(self, request, timeout):
        self.calls += 1
        raise self.error


def failing(error, slept, **options):
    made = Fetcher(UrlPolicy({"127.0.0.1"}, ("http",)), sleep=slept.append, **options)
    made.opener = Failing(error)
    return made


def test_certificate_failure_is_not_retried():
    error = urllib.error.URLError(ssl.SSLCertVerificationError("bad certificate"))
    made = failing(error, [], attempts=5)
    with pytest.raises(FetchError, match="certificate verification failed"):
        made.get_bytes("http://127.0.0.1/x")
    assert made.opener.calls == 1


@pytest.mark.parametrize("asked, waited", [("30", 30), ("9999", 120), ("soon", 5)])
def test_retry_after_is_honoured_and_capped(asked, waited):
    headers = Message()
    headers["Retry-After"] = asked
    slept = []
    made = failing(urllib.error.HTTPError("u", 429, "slow", headers, None), slept,
                   attempts=2, min_interval=0)
    with pytest.raises(FetchError, match="after 2 attempts"):
        made.get_bytes("http://127.0.0.1/x")
    assert slept == [waited]


def test_requests_are_spaced_and_permanent_errors_are_not_retried():
    slept = []
    made = failing(urllib.error.HTTPError("u", 404, "no", Message(), None), slept,
                   min_interval=60)
    for _ in range(2):
        with pytest.raises(FetchError, match="HTTP 404"):
            made.get_bytes("http://127.0.0.1/x")
    assert made.opener.calls == 2 and len(slept) == 1 and 0 < slept[0] <= 60


# ------------------------------------------------------------------ collector exit codes
@pytest.fixture
def collector(tmp_path, monkeypatch, server):  # noqa: F811
    dirs = config.DataDirs(tmp_path / "r", tmp_path / "d", tmp_path / "n", tmp_path / "m")
    monkeypatch.setattr(config, "load", lambda *a, **k: dirs)
    monkeypatch.setattr(collect, "acquire_or_reference",
                        lambda f, r, root, d: archive.acquire(f, r, root, d.manifests,
                                                              now=NOW, min_free=0))
    return dirs, server


def test_weekly_partial_failure_exits_1_and_all_good_exits_0(collector, monkeypatch, capsys):
    dirs, base = collector
    monkeypatch.setattr(collect, "Fetcher", lambda **k: Portal(base))
    assert collect.main(["weekly"]) == 1
    results = json.loads(capsys.readouterr().out)["results"]
    assert [r["ok"] for r in results] == [True, True, False, True]
    monkeypatch.setattr(collect, "WEEKLY", (("groundwater", ()),))
    assert collect.main(["weekly"]) == 0
    assert len(list((dirs.manifests / "runs").glob("weekly_*.json"))) == 2


def test_unexpected_fault_in_one_source_doesnt_stop_others_or_leak_paths(collector,
                                                                         monkeypatch):
    dirs, base = collector

    class Odd(Portal):
        def get_bytes(self, url):
            if "ground" in url:
                raise PermissionError(13, "denied", str(dirs.manifests / "x"))
            if "telemetry-hourly-telangana" in url:
                return b'{"success": true, "result": {"resources": [1]}}'
            return super().get_bytes(url)

    run = collect.weekly(Odd(base), dirs, now=NOW)
    ok = {r["dataset"]: r["ok"] for r in run["results"]}
    assert ok == {"groundwater": False, "rainfall-telangana": False, "rainfall-cwc": False,
                  "rainfall-imd": True}
    errors = " ".join(r.get("error", "") for r in run["results"])
    assert "PermissionError" in errors and str(dirs.manifests) not in errors
    assert str(dirs.manifests).replace("\\", "\\\\") not in errors


def test_second_collection_exits_3_without_a_request(collector, monkeypatch, capsys):
    dirs, _ = collector
    monkeypatch.setattr(collect, "Fetcher", lambda **k: pytest.fail("must not start"))
    with collect.lock(dirs):
        assert collect.main(["weekly"]) == collect.BUSY
    assert "another collection" in capsys.readouterr().err


def test_verify_command_exit_code_follows_the_archive(collector, capsys):
    dirs, base = collector
    done = archive.acquire(fetcher(), resource(base), dirs.download, dirs.manifests, now=NOW,
                           min_free=0)
    assert collect.main(["verify"]) == 0
    with open(done["path"], "ab") as handle:
        handle.write(b"!")
    assert collect.main(["verify"]) == 1


# ------------------------------------------------------------------ store damage, rollback
def two_publications(world):  # noqa: F811
    world.run()
    world.source(network(end=END + timedelta(days=1)))
    world.run(at=ISSUED + timedelta(days=1))
    assert world.store.index()["current"] == 2


def contents(store, publication_id):
    base = store.folder(store.entry(publication_id))
    return {p.relative_to(base).as_posix(): p.read_bytes()
            for p in base.rglob("*") if p.is_file()}


def test_damaged_current_publication_fails_runs_until_rolled_back(world):  # noqa: F811
    two_publications(world)
    before = contents(world.store, 1)
    manifest = world.store.folder(world.store.entry(2)) / "manifest.json"
    manifest.write_text("{", encoding="utf-8")
    assert [r["ok"] for r in world.store.verify()] == [True, False]
    world.source(network(end=END + timedelta(days=2)))
    code, record = world.run(at=ISSUED + timedelta(days=2))
    assert (code, record["status"]) == (1, "failed")
    assert str(world.root) not in record["error"]
    with world.store.lock():
        world.store.rollback(1, "publication 2 is damaged")
    assert world.store.index()["current"] == 1
    code, record = world.run(at=ISSUED + timedelta(days=2))
    assert (code, record["status"]) == (0, "succeeded")
    assert world.store.index()["current"] == 3 and contents(world.store, 1) == before
    assert manifest.read_text(encoding="utf-8") == "{"  # kept, not repaired or removed


def test_rollback_survives_an_unchanged_run(world):  # noqa: F811
    two_publications(world)
    world.store.rollback(1, "bad input")
    code, record = world.run(at=ISSUED + timedelta(days=1))
    assert record["status"] == "skipped_unchanged" and world.store.index()["current"] == 1


def test_rollback_to_an_unknown_publication_changes_nothing(world):  # noqa: F811
    two_publications(world)
    before = (world.store.root / "index.json").read_bytes()
    with pytest.raises(StoreError, match="no publication"):
        world.store.rollback(9, "typo")
    assert (world.store.root / "index.json").read_bytes() == before


def test_interrupted_index_write_keeps_the_previous_publication(world, monkeypatch):  # noqa: F811
    two_publications(world)
    before = (world.store.root / "index.json").read_bytes()

    def crash(source, target):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(store_module.os, "replace", crash)
        with pytest.raises(KeyboardInterrupt):
            world.store.rollback(1, "interrupted")
    assert (world.store.root / "index.json").read_bytes() == before
    world.store.rollback(1, "again")
    assert world.store.index()["current"] == 1


def test_replace_waits_for_a_reader_and_gives_up_eventually(tmp_path, monkeypatch):
    real, calls = os.replace, []

    def busy(source, target):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError(13, "in use")
        real(source, target)

    monkeypatch.setattr(store_module.os, "replace", busy)
    Store(tmp_path).write_refresh_status({"a": 1})
    assert Store(tmp_path).refresh_status() == {"a": 1} and len(calls) == 3
    monkeypatch.setattr(store_module, "REPLACE_ATTEMPTS", 2)
    calls.clear()
    with pytest.raises(PermissionError):
        Store(tmp_path).write_refresh_status({"a": 2})
    assert Store(tmp_path).refresh_status() == {"a": 1}


@pytest.mark.parametrize("damage", ["", "{", "[]", '{"current": 1}'])
def test_corrupted_index_stops_the_run_and_is_left_alone(world, damage):  # noqa: F811
    world.run()
    path = world.store.root / "index.json"
    path.write_text(damage, encoding="utf-8")
    with pytest.raises(StoreError, match="index.json is unreadable"):
        world.run()
    assert path.read_text(encoding="utf-8") == damage
    assert len(list((world.store.root / "publications").iterdir())) == 1


def test_corrupted_refresh_status_is_a_clear_error(tmp_path):
    (tmp_path / "refresh_status.json").write_text("{", encoding="utf-8")
    with pytest.raises(StoreError, match="refresh_status.json is unreadable"):
        Store(tmp_path).refresh_status()


def test_damaged_run_log_lines_are_skipped_and_ids_not_reused(world):  # noqa: F811
    world.run()
    log = world.store.root / "runs.jsonl"
    with open(log, "ab") as handle:
        handle.write(b'[1]\n{"no": "id"}\n\xff\xfe\n{"run_id": 9, "note": "\xe0\xb0')
    assert list(world.store.runs()) == [1]
    log.unlink()  # run log lost entirely
    assert world.store.next_run_id() == 2
    assert world.run()[1]["run_id"] == 2


def test_command_exit_codes_on_a_temporary_store(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(pipeline.ml_paths, "ARTIFACTS_ROOT", tmp_path / "artifacts")
    dirs = config.DataDirs(tmp_path / "r", tmp_path / "d", tmp_path / "n", tmp_path / "m")
    monkeypatch.setattr(pipeline.data_config, "load", lambda *a, **k: dirs)
    store = Store(tmp_path / "artifacts" / "publications")
    assert pipeline.main(["verify"]) == pipeline.DONE
    assert pipeline.main(["rollback"]) == pipeline.GATE
    assert pipeline.main(["rollback", "1", "--note", "x"]) == pipeline.FAILED
    with store.lock():
        assert pipeline.main(["--local-only"]) == pipeline.BUSY
    (store.root / "index.json").write_text("{", encoding="utf-8")
    capsys.readouterr()
    assert pipeline.main(["verify"]) == pipeline.FAILED
    assert str(tmp_path) not in capsys.readouterr().err

    def full(self):
        raise OSError(errno.ENOSPC, "No space left on device", str(tmp_path))

    monkeypatch.setattr(Store, "verify", full)
    assert pipeline.main(["verify"]) == pipeline.FAILED
    assert str(tmp_path) not in capsys.readouterr().err


# ------------------------------------------------------------------ weekly script
STUB = """import os, sys
step = sys.argv[1] if len(sys.argv) > 1 else "publish"
name = "{module}"
if name == "collect":
    name = step
elif "--dry-run" in sys.argv:
    name = "dry"
else:
    name = "publish"
print("ran " + name + " " + os.environ.get("USERPROFILE", ""))
print("to stderr", file=sys.stderr)
raise SystemExit(int(os.environ.get("STUB_" + name.upper(), "0")))
"""


@pytest.fixture(scope="module")
def script_repo(tmp_path_factory):
    if os.name != "nt":
        pytest.skip("Windows PowerShell script")
    root = tmp_path_factory.mktemp("repo")
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(root / "ml" / ".venv")],
                   check=True)
    package = root / "backend" / "pipeline"
    package.mkdir(parents=True)
    for init in (root / "backend", package):
        (init / "__init__.py").write_text("", encoding="utf-8")
    for module in ("collect", "run"):
        (package / f"{module}.py").write_text(STUB.replace("{module}", module), "utf-8")
    (root / "backend" / "scripts").mkdir()
    source = pipeline.Path(__file__).resolve().parents[1] / "scripts" / "run_weekly_collect.ps1"
    shutil.copy(source, root / "backend" / "scripts" / source.name)
    return root


def script(root, *flags, **codes):
    env = {**os.environ, **{f"STUB_{k.upper()}": str(v) for k, v in codes.items()}}
    env.pop("PYTHONPATH", None)
    done = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
         str(root / "backend" / "scripts" / "run_weekly_collect.ps1"), *flags],
        env=env, capture_output=True, text=True, timeout=120)
    logs = sorted((root / "ml" / "artifacts" / "logs").glob("weekly_*.log"))
    return done.returncode, done.stdout, logs


@pytest.mark.parametrize("flags, codes, expected, published", [
    ((), {}, 0, True),
    ((), {"weekly": 1}, 1, True),            # a failed source still publishes held data
    ((), {"weekly": 1, "publish": 2}, 2, True),
    ((), {"publish": 3}, 3, True),
    ((), {"weekly": 3}, 3, False),           # another collection: publish nothing
    (("-SkipPublish",), {"weekly": 1}, 1, False),
    (("-Check",), {"verify": 1, "dry": 3}, 3, False),
    (("-Check",), {}, 0, False),
])
def test_weekly_script_exit_codes(script_repo, flags, codes, expected, published):
    shutil.rmtree(script_repo / "ml" / "artifacts", ignore_errors=True)
    code, out, logs = script(script_repo, *flags, **codes)
    assert code == expected
    assert ("== local publication" in out) is published


def test_weekly_script_bounds_and_masks_its_logs(script_repo):
    folder_ = script_repo / "ml" / "artifacts" / "logs"
    shutil.rmtree(folder_, ignore_errors=True)
    folder_.mkdir(parents=True)
    for number in range(60):
        (folder_ / f"weekly_20200101T0000{number:02d}.log").write_text("old")
    (folder_ / "other.log").write_text("not ours")
    code, _, logs = script(script_repo)
    assert code == 0 and len(logs) == 52 and (folder_ / "other.log").exists()
    text = logs[-1].read_text(encoding="utf-8-sig")
    assert "ran publish <home>" in text and "to stderr" in text
    assert os.environ["USERPROFILE"] not in text
