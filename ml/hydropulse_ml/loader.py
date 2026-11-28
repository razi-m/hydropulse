"""Chunked, read-only loader for the NWDP groundwater CSV files.

Source files are opened in binary read mode only. Encoding repair happens in
memory. Timestamps and values are passed through as the source strings:
parsing and validation are in ``validation``.

The standard ``csv`` reader is used so that a row with too few fields can be
told apart from a row with empty values.
"""

import codecs
import csv
import hashlib
import io
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

import pandas as pd

from .identity import IdentityError, repair_encoding, source_key, station_id

SOURCE_COLUMNS = {
    "Station": "raw_station",
    "District": "raw_district",
    "District LGD Code": "district_lgd_code",
    "Latitude": "latitude_raw",
    "Longitude": "longitude_raw",
    "Data Acquisition Time": "measured_at_raw",
    "Groundwater Level Telemetry 6 Hourly (meter)": "value_raw",
}
IDENTITY_COLUMNS = ["raw_district", "raw_station", "latitude_raw", "longitude_raw"]
DEFAULT_CHUNK_ROWS = 200_000

_DECODE_ERRORS = "hydropulse_cp1252_fallback"
_decode_fallbacks: Counter = Counter()


def _cp1252_fallback(error: UnicodeDecodeError):
    """Decode bytes that are not valid UTF-8 as cp1252, in memory."""
    _decode_fallbacks["bytes"] += error.end - error.start
    return error.object[error.start:error.end].decode("cp1252", errors="replace"), error.end


codecs.register_error(_DECODE_ERRORS, _cp1252_fallback)


class SourceSchemaError(ValueError):
    """The file does not have the expected structure."""


@dataclass
class LoadStats:
    rows_read: int = 0
    rows_identified: int = 0
    rows_rejected: Counter = field(default_factory=Counter)
    decode_fallback_bytes: int = 0
    rows_with_replacement_character: int = 0
    rows_incomplete: int = 0
    blank_lines_skipped: int = 0


@dataclass
class Chunk:
    rows: pd.DataFrame
    rejected: pd.DataFrame


def list_source_files(raw_dir: Path) -> list[Path]:
    """Top-level CSV files, in name order."""
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"raw dataset directory not found: {raw_dir}")
    files = sorted(p for p in raw_dir.iterdir() if p.is_file() and p.suffix.lower() == ".csv")
    if not files:
        raise FileNotFoundError(f"no CSV files in raw dataset directory: {raw_dir}")
    return files


def file_md5(path: Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _identify(item: tuple) -> tuple:
    district, name, latitude, longitude = item
    try:
        key = source_key(district, name, latitude, longitude)
    except IdentityError as error:
        return None, None, error.reason
    return key, station_id(key), None


def iter_chunks(path: Path, stats: LoadStats, chunk_rows: int = DEFAULT_CHUNK_ROWS,
                cache: dict | None = None) -> Iterator[Chunk]:
    """Yield identified and rejected rows of one source file, chunk by chunk.

    ``source_row`` is the 1-based data record number within the file.
    ``incomplete`` marks rows with fewer fields than the header; their missing
    fields are empty strings. A row with more fields than the header fails the
    file, because its columns cannot be trusted.
    """
    cache = {} if cache is None else cache
    with open(path, "rb") as binary:
        text = io.TextIOWrapper(binary, encoding="utf-8-sig", errors=_DECODE_ERRORS, newline="")
        reader = csv.reader(text, strict=True)
        before = _decode_fallbacks["bytes"]
        try:
            header = next(reader, None)
            if header is None:
                raise SourceSchemaError(f"{path.name}: file is empty")
            positions = _column_positions(header, path.name)
            width, records, number = len(header), [], 0
            for fields in reader:
                if not fields:
                    stats.blank_lines_skipped += 1
                    continue
                number += 1
                if len(fields) > width:
                    raise SourceSchemaError(
                        f"{path.name}: record {number} has more fields than the header")
                incomplete = len(fields) < width
                if incomplete:
                    fields = fields + [""] * (width - len(fields))
                records.append([fields[i] for i in positions] + [number, incomplete])
                if len(records) >= chunk_rows:
                    stats.decode_fallback_bytes += _decode_fallbacks["bytes"] - before
                    yield _attach_identity(_frame(records, path.name), stats, cache)
                    records, before = [], _decode_fallbacks["bytes"]
            stats.decode_fallback_bytes += _decode_fallbacks["bytes"] - before
            if records:
                yield _attach_identity(_frame(records, path.name), stats, cache)
        except csv.Error as error:
            raise SourceSchemaError(f"{path.name}: line {reader.line_num}: {error}") from None


def _column_positions(header: list[str], file_name: str) -> list[int]:
    missing = [c for c in SOURCE_COLUMNS if c not in header]
    if missing:
        raise SourceSchemaError(f"{file_name}: missing columns {missing}")
    repeated = [c for c in SOURCE_COLUMNS if header.count(c) > 1]
    if repeated:
        raise SourceSchemaError(f"{file_name}: repeated columns {repeated}")
    return [header.index(c) for c in SOURCE_COLUMNS]


def _frame(records: list[list], file_name: str) -> pd.DataFrame:
    frame = pd.DataFrame(records, columns=[*SOURCE_COLUMNS.values(), "source_row", "incomplete"])
    frame["source_file"] = file_name
    return frame


def _attach_identity(frame: pd.DataFrame, stats: LoadStats, cache: dict) -> Chunk:
    items = list(zip(*(frame[c] for c in IDENTITY_COLUMNS)))
    for item in dict.fromkeys(items):
        if item not in cache:
            cache[item] = _identify(item)
    resolved = [cache[item] for item in items]
    frame["source_key"] = [r[0] for r in resolved]
    frame["station_id"] = [r[1] for r in resolved]
    frame["reject_reason"] = [r[2] for r in resolved]
    bad = frame["reject_reason"].notna()
    good = frame[~bad].drop(columns="reject_reason").reset_index(drop=True)
    good["source_name"] = [repair_encoding(name) for name in good["raw_station"]]
    stats.rows_read += len(frame)
    stats.rows_identified += len(good)
    stats.rows_incomplete += int(frame["incomplete"].sum())
    stats.rows_rejected.update(frame.loc[bad, "reject_reason"].tolist())
    stats.rows_with_replacement_character += sum("\ufffd" in name for name in good["source_name"])
    rejected = frame[bad].drop(columns=["source_key", "station_id"]).reset_index(drop=True)
    return Chunk(rows=good, rejected=rejected)
