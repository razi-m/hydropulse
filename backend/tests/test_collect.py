"""Snapshot collection tests against a loopback server and temporary folders."""

import hashlib
import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from backend.pipeline import archive, ckan, collect, config, imd
from backend.pipeline.fetch import Fetcher, FetchError, UrlPolicy

BODY = ("Station,Data Acquisition Time\n"
        + "".join(f"a,{d:02d}-01-2024 06:00\n" for d in range(1, 29))).encode()
MD5 = hashlib.md5(BODY).hexdigest()
NOW = datetime(2026, 11, 29, tzinfo=timezone.utc)


class Handler(BaseHTTPRequestHandler):
    plan: list = []
    seen: list = []

    def do_GET(self):  # noqa: N802
        Handler.seen.append((self.path, self.headers.get("Range")))
        step = Handler.plan.pop(0) if Handler.plan else "ok"
        if step == "503":
            self.send_response(503)
            self.end_headers()
            return
        if step == "redirect":
            self.send_response(302)
            self.send_header("Location", "http://evil.invalid/x")
            self.end_headers()
            return
        start = 0
        wanted = self.headers.get("Range")
        if wanted and step != "ignore-range":
            start = int(wanted.split("=")[1].rstrip("-"))
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{len(BODY) - 1}/{len(BODY)}")
        else:
            self.send_response(200)
        payload = BODY[start:]
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload[:100] if step == "truncate" else payload)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        Handler.seen.append((self.path, self.rfile.read(length).decode()))
        self.send_response(200)
        self.send_header("Content-Length", str(len(BODY)))
        self.end_headers()
        self.wfile.write(BODY)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    Handler.plan, Handler.seen = [], []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def fetcher(attempts=3):
    return Fetcher(UrlPolicy({"127.0.0.1"}, ("http",)), attempts=attempts, timeout=5,
                   sleep=lambda s: None)


def resource(base, **changes):
    values = dict(dataset_id="d", resource_id="res-1", url=f"{base}/file.csv", name="file",
                  publisher_md5=MD5, published_modified="2026-11-28T00:00:00",
                  published_size=len(BODY), licence="Other (Open)")
    return archive.Resource(**{**values, **changes})


def get(tmp_path, res, **options):
    return archive.acquire(options.pop("fetch", fetcher()), res, tmp_path / "snap",
                           tmp_path / "manifests", now=NOW, min_free=0, **options)


# ------------------------------------------------------------------ download
def test_download_records_provenance(server, tmp_path):
    done = get(tmp_path, resource(server))
    path = tmp_path / "snap" / "res-1" / f"20261129_{MD5}.csv"
    assert path.read_bytes() == BODY and done["path"] == str(path) and not done["reused"]
    manifest = archive.read_manifest(path)
    for key, value in {"source_url": f"{server}/file.csv", "resource_id": "res-1",
                       "published_modified": "2026-11-28T00:00:00", "md5": MD5,
                       "size_bytes": len(BODY), "licence": "Other (Open)",
                       "verification": archive.VERIFIED,
                       "sha256": hashlib.sha256(BODY).hexdigest()}.items():
        assert manifest[key] == value
    assert manifest["coverage"]["rows"] == 28
    assert manifest["coverage"]["first"] == "2024-01-01T06:00:00"
    assert manifest["coverage"]["last"] == "2024-01-28T06:00:00"
    assert not list(path.parent.glob("*.part"))
    assert len((tmp_path / "manifests" / "catalog.jsonl").read_text().splitlines()) == 1


def test_existing_snapshot_is_reused_without_a_request(server, tmp_path):
    first = get(tmp_path, resource(server))
    stamp = (tmp_path / "snap" / "res-1" / f"20261129_{MD5}.csv").stat().st_mtime_ns
    Handler.seen.clear()
    again = get(tmp_path, resource(server))
    assert again["reused"] and again["path"] == first["path"] and Handler.seen == []
    assert (tmp_path / "snap" / "res-1" / f"20261129_{MD5}.csv").stat().st_mtime_ns == stamp


def test_unchanged_content_without_checksum_is_not_duplicated(server, tmp_path):
    res = resource(server, publisher_md5=None, published_size=None)
    first, second = get(tmp_path, res), get(tmp_path, res)
    assert first["verification"] == archive.UNVERIFIED and second["reused"]
    assert len(list((tmp_path / "snap" / "res-1").glob("*.csv"))) == 1


def test_damaged_snapshot_is_kept_and_reported(server, tmp_path):
    path = tmp_path / "snap" / "res-1" / f"20261129_{MD5}.csv"
    get(tmp_path, resource(server))
    path.write_bytes(b"changed")
    with pytest.raises(archive.ArchiveError, match="damaged"):
        get(tmp_path, resource(server))
    assert path.read_bytes() == b"changed"
    assert archive.verify(tmp_path / "snap") == [{"path": str(path), "ok": False}]


def test_checksum_mismatch_never_enters_the_archive(server, tmp_path):
    with pytest.raises(archive.ArchiveError, match="checksum mismatch"):
        get(tmp_path, resource(server, publisher_md5="0" * 32))
    folder = tmp_path / "snap" / "res-1"
    assert not list(folder.glob("*.csv")) and len(list(folder.glob("*.rejected"))) == 1


def test_size_mismatch_without_checksum_is_rejected(server, tmp_path):
    with pytest.raises(archive.ArchiveError, match="size mismatch"):
        get(tmp_path, resource(server, publisher_md5=None, published_size=1))


@pytest.mark.parametrize("plan", [["503", "ok"], ["truncate", "ok"],
                                  ["truncate", "ignore-range"]])
def test_retry_and_resume(server, tmp_path, plan):
    Handler.plan = list(plan)
    assert get(tmp_path, resource(server))["md5"] == MD5
    if plan[0] == "truncate":
        assert Handler.seen[1][1] == "bytes=100-"


def test_gives_up_after_the_attempt_limit(server, tmp_path):
    Handler.plan = ["503"] * 5
    with pytest.raises(FetchError, match="after 3 attempts"):
        get(tmp_path, resource(server))
    assert len(Handler.seen) == 3


def test_partial_file_survives_for_a_later_run(server, tmp_path):
    Handler.plan = ["truncate"]
    with pytest.raises(FetchError):
        get(tmp_path, resource(server), fetch=fetcher(attempts=1))
    part = tmp_path / "snap" / "res-1" / f"{MD5}.part"
    assert part.stat().st_size == 100
    assert get(tmp_path, resource(server))["md5"] == MD5


def test_size_cap_and_disk_guard(server, tmp_path):
    with pytest.raises(FetchError, match="larger than"):
        get(tmp_path, resource(server), max_bytes=10)
    with pytest.raises(archive.ArchiveError, match="disk space"):
        archive.acquire(fetcher(), resource(server), tmp_path / "other", tmp_path / "m",
                        min_free=10 ** 18)


# ------------------------------------------------------------------ safety
@pytest.mark.parametrize("url", ["http://nwdp.nwic.gov.in/x", "https://evil.example/x",
                                 "file:///etc/passwd",
                                 "https://user:pw@nwdp.nwic.gov.in/x",
                                 "https://nwdp.nwic.gov.in.evil.example/x"])
def test_only_official_https_urls(url):
    with pytest.raises(FetchError):
        UrlPolicy().check(url)


def test_redirect_to_another_host_is_refused(server, tmp_path):
    Handler.plan = ["redirect"]
    with pytest.raises(FetchError, match="not allowed"):
        get(tmp_path, resource(server))


@pytest.mark.parametrize("changes", [{"resource_id": "../x"}, {"resource_id": "a/b"},
                                     {"resource_id": ""}, {"extension": "c/../v"}])
def test_unsafe_metadata_is_refused(server, tmp_path, changes):
    with pytest.raises(archive.ArchiveError, match="unsafe"):
        get(tmp_path, resource(server, **changes))


def test_download_folders_may_not_overlap_the_originals(tmp_path):
    raw = tmp_path / "raw"
    none = tmp_path / "absent.env"
    for download in (raw, raw / "inside", tmp_path):
        with pytest.raises(config.ConfigError, match="overlap"):
            config.load(none, {"HYDROPULSE_DATA_DIR": str(tmp_path / "data"),
                               "HYDROPULSE_RAW_DIR": str(raw),
                               "HYDROPULSE_DOWNLOAD_DIR": str(download)})
    good = config.load(none, {"HYDROPULSE_DATA_DIR": str(tmp_path / "data"),
                              "HYDROPULSE_RAW_DIR": str(raw)})
    assert good.download == (tmp_path / "data" / "snapshots").resolve()
    with pytest.raises(config.ConfigError, match="not set"):
        config.load(none, {})
    with pytest.raises(config.ConfigError, match="absolute"):
        config.load(none, {"HYDROPULSE_DATA_DIR": "relative"})


# ------------------------------------------------------------------ import, retention
def test_manual_import_copies_and_verifies(tmp_path):
    source = tmp_path / "manual.csv"
    source.write_bytes(BODY)
    res = resource("https://nwdp.nwic.gov.in")
    done = archive.import_file(source, res, tmp_path / "snap", tmp_path / "m", now=NOW)
    assert done["acquisition"] == "manual download" and source.read_bytes() == BODY
    with pytest.raises(archive.ArchiveError, match="checksum"):
        archive.import_file(source, resource("https://x", publisher_md5="1" * 32),
                            tmp_path / "snap2", tmp_path / "m", now=NOW)
    assert not list((tmp_path / "snap2").rglob("*.part"))


def test_retention_only_reports(tmp_path):
    root = tmp_path / "snap"
    for day in range(1, 7):
        source = tmp_path / f"{day}.csv"
        source.write_bytes(BODY + str(day).encode())
        archive.import_file(source, resource("https://x", publisher_md5=None,
                                             published_size=None), root, tmp_path / "m",
                            now=datetime(2026, 12, day, tzinfo=timezone.utc))
    oldest = hashlib.md5(BODY + b"1").hexdigest()
    report = archive.retention_report(root, {oldest})
    assert [r["reason"] for r in report] == ["newest"] * 4 + [None, "pinned"]
    assert len(list(root.rglob("*.csv"))) == 6
    assert not hasattr(archive, "delete")


# ------------------------------------------------------------------ metadata
def test_metadata_parsing_treats_the_reply_as_untrusted():
    result = {"name": "d", "license_title": "Other (Open)", "resources": [
        {"id": "r1", "url": "https://nwdp.nwic.gov.in/a.csv", "name": "A", "format": "CSV",
         "hash": "MD5:" + MD5.upper(), "size": "12", "last_modified": "2026-11-28"},
        {"id": "r2", "url": "u", "name": "B", "hash": "not-a-hash", "size": None}]}
    first, second = ckan.resources(result)
    assert (first.publisher_md5, first.published_size, first.extension) == (MD5, 12, "csv")
    assert second.publisher_md5 is None and second.published_size is None


class Reply:
    def __init__(self, body):
        self.body = body

    def get_bytes(self, url):
        return self.body


@pytest.mark.parametrize("body", [b"<html>", b'{"success": false}', b'{"x": 1}'])
def test_bad_metadata_reply(body):
    with pytest.raises(FetchError):
        ckan.package(Reply(body), "d")


def test_saved_metadata_is_never_overwritten(tmp_path):
    dirs = config.DataDirs(tmp_path / "r", tmp_path / "d", tmp_path / "n", tmp_path / "m")
    path = collect.save_metadata(dirs, "d", {"a": 1}, now=NOW)
    assert json.loads(path.read_text()) == {"a": 1}
    with pytest.raises(FileExistsError):
        collect.save_metadata(dirs, "d", {"a": 2}, now=NOW)
    assert collect.root_for(dirs, "rainfall-cwc") == dirs.rainfall
    assert collect.root_for(dirs, "groundwater") == dirs.download


def test_a_version_held_as_an_original_is_not_downloaded(server, tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    original = raw / "o.csv"
    original.write_bytes(BODY)
    stamp = original.stat().st_mtime_ns
    dirs = config.DataDirs(raw, tmp_path / "d", tmp_path / "n", tmp_path / "m")
    done = collect.acquire_or_reference(fetcher(), resource(server), dirs.download, dirs)
    assert done["reused"] and done["path"] == str(original) and Handler.seen == []
    assert original.stat().st_mtime_ns == stamp and not dirs.download.exists()
    changed = resource(server, publisher_md5=None)
    assert not collect.acquire_or_reference(fetcher(), changed, dirs.download, dirs,
                                            min_free=0)["reused"]


def test_form_download_posts_and_is_not_fetched_twice(server, tmp_path):
    res = resource(server, publisher_md5=None, form={"rain": "2024"}, extension="grd")
    done = get(tmp_path, res)
    assert done["request_form"] == {"rain": "2024"} and done["coverage"] is None
    assert Handler.seen == [("/file.csv", "rain=2024")]
    again = archive.find_by_resource(tmp_path / "snap", "res-1")
    assert again["reused"] and again["md5"] == MD5
    assert archive.find_by_resource(tmp_path / "snap", "other") is None


def test_imd_year_sizes_and_wrong_size_is_rejected(server, tmp_path):
    assert imd.expected_bytes(2023) == 25_425_900
    assert imd.expected_bytes(2024) == 25_495_560
    assert imd.resource(2024).form == {"rain": "2024"}
    with pytest.raises(archive.ArchiveError, match="size mismatch"):
        get(tmp_path, resource(server, publisher_md5=None, form={"rain": "1"},
                               published_size=imd.expected_bytes(2024)))


class Portal:
    """Metadata from memory, files from the loopback server; one dataset is broken."""

    def __init__(self, base):
        self.base, self.real = base, fetcher()

    def get_bytes(self, url):
        dataset = url.split("id=")[1]
        if "cwc" in dataset:
            raise FetchError("portal down")
        name = "Telangana DistrictWise"
        return json.dumps({"success": True, "result": {"name": dataset, "resources": [
            {"id": "res-" + dataset[:12], "url": f"{self.base}/f.csv", "name": name,
             "format": "CSV", "hash": MD5, "size": len(BODY)}]}}).encode()

    def download(self, *args, **kwargs):
        return self.real.download(*args, **kwargs)


def test_weekly_collects_what_it_can_and_records_the_run(server, tmp_path, monkeypatch):
    monkeypatch.setattr(archive, "MIN_FREE_BYTES", 0)
    dirs = config.DataDirs(tmp_path / "r", tmp_path / "d", tmp_path / "n", tmp_path / "m")
    monkeypatch.setattr(collect, "acquire_or_reference",
                        lambda f, r, root, d: archive.acquire(f, r, root, d.manifests,
                                                              now=NOW, min_free=0))
    run = collect.weekly(Portal(server), dirs, now=NOW)
    ok = {r["dataset"]: r["ok"] for r in run["results"]}
    assert ok == {"groundwater": True, "rainfall-telangana": True, "rainfall-cwc": False,
                  "rainfall-imd": True}
    assert len(list((tmp_path / "m" / "runs").glob("weekly_*.json"))) == 1
    (tmp_path / "m" / "pins.json").write_text(json.dumps([{"md5": MD5}]))
    assert collect.pinned(dirs) == {MD5}
    assert all(r["reason"] == "pinned" for r in archive.retention_report(dirs.download, {MD5}))
