"""Load one station's cleaned readings and daily levels from the original files.

Uses the same loader and cleaning functions as the full run. Cleaning rules act
per station, so filtering to one station first gives identical results.
"""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from . import daily, validation
from .loader import LoadStats, file_md5, iter_chunks, list_source_files


@dataclass
class StationData:
    station_id: str
    readings: pd.DataFrame
    daily_levels: pd.DataFrame
    inputs: list
    as_of: pd.Timestamp
    source_key: str


def load_station(raw_dir: Path, station_id: str,
                 cleaning: validation.CleaningConfig = validation.CleaningConfig()) -> StationData:
    """``as_of`` is the newest measurement day in the inputs, across all stations."""
    stats, cache, inputs, per_file, newest, keys = LoadStats(), {}, [], [], [], set()
    for path in list_source_files(raw_dir):
        inputs.append({"file": path.name, "md5": file_md5(path)})
        parts = []
        for chunk in iter_chunks(path, stats, cache=cache):
            parsed, _ = validation.parse_rows(chunk.rows, cleaning)
            if len(parsed):
                newest.append(parsed["measured_at"].max())
            parts.append(parsed[parsed["station_id"] == station_id])
            keys.update(chunk.rows.loc[chunk.rows["station_id"] == station_id, "source_key"])
        parsed = pd.concat(parts, ignore_index=True)
        if len(parsed):
            per_file.append(validation.collapse_duplicates(parsed, cleaning)[0])
    if not per_file:
        raise ValueError(f"station {station_id} has no readings in {raw_dir}")
    merged, _ = validation.merge_snapshots(per_file, cleaning)
    flagged = validation.flag_readings(merged, cleaning)
    as_of = max(newest).normalize()
    return StationData(station_id, flagged, daily.daily_levels(flagged, as_of), inputs, as_of,
                       sorted(keys)[0])
