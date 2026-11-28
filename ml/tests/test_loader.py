import csv
import json

import pandas as pd
import pytest

from hydropulse_ml import config
from hydropulse_ml.loader import (LoadStats, SourceSchemaError, file_md5, iter_chunks,
                                  list_source_files)
from hydropulse_ml.local_run import OutputLocationError, run
from hydropulse_ml.stations import StationIdCollision, StationRegistry
from synthetic import HEADER, row, write_csv


def load(path, chunk_rows=1000):
    stats = LoadStats()
    chunks = list(iter_chunks(path, stats, chunk_rows=chunk_rows))
    return (pd.concat([c.rows for c in chunks], ignore_index=True),
            pd.concat([c.rejected for c in chunks], ignore_index=True), stats)


def read_records(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_chunked_load_keeps_every_row_and_source_strings(tmp_path):
    path = write_csv(tmp_path / "a.csv", [
        row(i, time=f"{i:02d}-01-2026 06:00", value="-13.050") for i in range(1, 8)])
    rows, rejected, stats = load(path, chunk_rows=3)
    assert list(rows["source_row"]) == list(range(1, 8))
    assert rows["value_raw"].eq("-13.050").all()  # no numeric conversion, no sign flip
    assert rows["measured_at_raw"].iloc[6] == "07-01-2026 06:00"
    assert (stats.rows_read, stats.rows_identified, len(rejected)) == (7, 7, 0)


def test_blank_values_stay_blank_strings(tmp_path):
    path = write_csv(tmp_path / "a.csv", [row(1, value=""), row(2, value="NA")])
    rows, _, _ = load(path)
    assert list(rows["value_raw"]) == ["", "NA"]


def test_quoted_field_with_comma(tmp_path):
    path = write_csv(tmp_path / "a.csv", [row(1, station='"Colony, Block A"')])
    rows, _, _ = load(path)
    assert rows["source_name"].iloc[0] == "Colony, Block A"


def test_unidentifiable_rows_are_counted_not_dropped_silently(tmp_path):
    path = write_csv(tmp_path / "a.csv", [row(1), row(2, lat=""), row(3, station="-")])
    rows, rejected, stats = load(path, chunk_rows=2)
    assert len(rows) == 1
    assert dict(stats.rows_rejected) == {"invalid_latitude": 1, "missing_station_name": 1}
    assert list(rejected["source_row"]) == [2, 3]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252"])
def test_encodings_repaired_in_memory(tmp_path, encoding):
    path = write_csv(tmp_path / "a.csv", [row(1, station="Ali Café")], encoding=encoding)
    original = path.read_bytes()
    rows, _, stats = load(path)
    assert rows["source_name"].iloc[0] == "Ali Café"
    assert stats.decode_fallback_bytes == (1 if encoding == "cp1252" else 0)
    assert path.read_bytes() == original


def test_literal_replacement_character_is_counted(tmp_path):
    path = write_csv(tmp_path / "a.csv", [row(1, station="Ali Caf�")])
    _, _, stats = load(path)
    assert stats.rows_with_replacement_character == 1


@pytest.mark.parametrize("rows", [
    [row(1), row(2) + ",extra"],
    [row(1) + ",extra", row(2) + ",extra"],
])
def test_rows_with_too_many_fields_fail(tmp_path, rows):
    with pytest.raises(SourceSchemaError):
        load(write_csv(tmp_path / "a.csv", rows))


def test_missing_column_fails(tmp_path):
    path = write_csv(tmp_path / "a.csv", [row(1)], header=HEADER.replace("Latitude", "Lat"))
    with pytest.raises(SourceSchemaError, match="Latitude"):
        load(path)


def test_empty_file_fails(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes(b"")
    with pytest.raises(SourceSchemaError):
        load(path)


def test_source_files_sorted_and_non_csv_ignored(tmp_path):
    for name in ("b.csv", "a.CSV", "note.txt"):
        (tmp_path / name).write_text("x")
    assert [p.name for p in list_source_files(tmp_path)] == ["a.CSV", "b.csv"]


def test_missing_or_empty_raw_directory(tmp_path):
    with pytest.raises(FileNotFoundError):
        list_source_files(tmp_path / "absent")
    with pytest.raises(FileNotFoundError):
        list_source_files(tmp_path)


def test_md5(tmp_path):
    path = tmp_path / "a.bin"
    path.write_bytes(b"abc")
    assert file_md5(path) == "900150983cd24fb0d6963f7d28e17f72"


@pytest.fixture
def two_files(tmp_path):
    raw = tmp_path / "raw"
    write_csv(raw / "a_2021.csv", [
        row(1, station="Golconda  Mandal"),
        row(2, station="Other", lat="17.40000000"),
    ])
    write_csv(raw / "b_2026.csv", [
        row(1, station="Golconda Mandal", lat="17.30001000"),
        row(2, lat="bad"),
    ])
    return raw, tmp_path / "artifacts"


def test_run_builds_stations_aliases_and_manifest(two_files):
    raw, artifacts = two_files
    manifest = run(raw, artifacts / "run", artifacts_root=artifacts)
    stations = read_records(artifacts / "run" / "identity" / "stations.csv")
    aliases = read_records(artifacts / "run" / "identity" / "station_aliases.csv")
    summary = json.loads((artifacts / "run" / "identity" / "station_summary.json").read_text("utf-8"))

    assert manifest["rows_read"] == 4
    assert manifest["rows_rejected"] == {"invalid_latitude": 1}
    assert manifest["stations"] == len(stations) == len(aliases) == 2
    assert manifest["stations_with_multiple_raw_variants"] == 1
    assert {a["source_key"] for a in aliases} == {s["source_key"] for s in stations}
    assert all(a["reason"] == "initial" for a in aliases)
    merged = next(s for s in stations if s["display_name"] == "Golconda Mandal")
    assert merged["source_name"] == "Golconda  Mandal"  # first spelling seen
    assert merged["source_latitude"] == merged["display_latitude"] == "17.300000"
    assert merged["coord_status"] == "unverified"
    assert merged["is_pilot"] == "False"
    variants = next(s for s in summary if s["station_id"] == merged["id"])
    assert variants["rows_by_file"] == {"a_2021.csv": 1, "b_2026.csv": 1}


def test_outputs_do_not_depend_on_chunk_size(two_files):
    raw, artifacts = two_files
    run(raw, artifacts / "one", artifacts_root=artifacts, chunk_rows=1)
    run(raw, artifacts / "many", artifacts_root=artifacts, chunk_rows=1000)
    names = sorted(p.relative_to(artifacts / "one").as_posix()
                   for p in (artifacts / "one").rglob("*.*") if p.name != "load_manifest.json")
    assert len(names) >= 9
    for name in names:
        assert (artifacts / "one" / name).read_bytes() == (artifacts / "many" / name).read_bytes()


def test_hash_collision_is_an_error():
    columns = ["station_id", "source_key", "raw_station", "source_name", "raw_district",
               "district_lgd_code", "latitude_raw", "longitude_raw", "source_file"]
    frame = pd.DataFrame([["st_x", "k1", *["a"] * 7], ["st_x", "k2", *["a"] * 7]], columns=columns)
    with pytest.raises(StationIdCollision):
        StationRegistry().add(frame)


@pytest.mark.parametrize("target", ["raw", "raw_child", "raw_parent", "elsewhere", "traversal"])
def test_output_location_is_restricted(two_files, target):
    raw, artifacts = two_files
    output = {
        "raw": raw, "raw_child": raw / "out", "raw_parent": raw.parent,
        "elsewhere": raw.parent / "elsewhere", "traversal": artifacts / ".." / "raw" / "out",
    }[target]
    with pytest.raises(OutputLocationError):
        run(raw, output, artifacts_root=artifacts)


def test_raw_dir_setting_precedence(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    value = tmp_path / "from file's folder"
    env_file.write_text(f"{config.RAW_DIR_VARIABLE}={value}\n", encoding="utf-8")
    monkeypatch.delenv(config.RAW_DIR_VARIABLE, raising=False)
    assert config.raw_dir(env_file) == value.resolve()
    monkeypatch.setenv(config.RAW_DIR_VARIABLE, str(tmp_path / "from_environment"))
    assert config.raw_dir(env_file) == (tmp_path / "from_environment").resolve()
    monkeypatch.delenv(config.RAW_DIR_VARIABLE)
    assert config.raw_dir(tmp_path / "none") == (config.ML_ROOT / "data" / "raw").resolve()
