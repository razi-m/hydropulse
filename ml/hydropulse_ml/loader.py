"""Chunked, read-only loader for the NWDP groundwater CSV files.

Source files are opened in binary read mode only. Encoding repair happens in
memory. Timestamps and values are passed through as the source strings:
parsing and validation belong to M1A-02.
"""

import codecs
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
    """
    cache = {} if cache is None else cache
    offset = 0
    with open(path, "rb") as binary:
        text = io.TextIOWrapper(binary, encoding="utf-8-sig", errors=_DECODE_ERRORS, newline="")
        before = _decode_fallbacks["bytes"]
        try:
            # All columns are read: with ``usecols`` pandas silently accepts rows
            # that have too many fields.
            with pd.read_csv(text, dtype=str, keep_default_na=False, na_filter=False,
                             chunksize=chunk_rows, on_bad_lines="error") as reader:
                for frame in reader:
                    stats.decode_fallback_bytes += _decode_fallbacks["bytes"] - before
                    frame = _select_columns(frame, path.name, offset)
                    offset += len(frame)
                    yield _attach_identity(frame, stats, cache)
                    before = _decode_fallbacks["bytes"]
        except pd.errors.EmptyDataError:
            raise SourceSchemaError(f"{path.name}: file is empty") from None
        except pd.errors.ParserError as error:
            raise SourceSchemaError(f"{path.name}: {error}") from None


def _select_columns(frame: pd.DataFrame, file_name: str, offset: int) -> pd.DataFrame:
    missing = [c for c in SOURCE_COLUMNS if c not in frame.columns]
    if missing:
        raise SourceSchemaError(f"{file_name}: missing columns {missing}")
    # pandas turns surplus leading fields into an index.
    if not isinstance(frame.index, pd.RangeIndex):
        raise SourceSchemaError(f"{file_name}: rows have more fields than the header")
    frame = frame[list(SOURCE_COLUMNS)].rename(columns=SOURCE_COLUMNS).fillna("")
    frame = frame.reset_index(drop=True)
    frame["source_file"] = file_name
    frame["source_row"] = range(offset + 1, offset + len(frame) + 1)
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
    stats.rows_rejected.update(frame.loc[bad, "reject_reason"].tolist())
    stats.rows_with_replacement_character += sum("�" in name for name in good["source_name"])
    rejected = frame[bad].drop(columns=["source_key", "station_id"]).reset_index(drop=True)
    return Chunk(rows=good, rejected=rejected)
