"""Two-tier validation and duplicate handling (TRD section 5.1). Pure functions.

Hard-invalid rows are rejected and counted. Suspect readings are kept with a
quality flag. Nothing is filled in or corrected.

Implementation choices where the TRD is silent (listed for review in M1A-05):

* A row with fewer fields than the header is hard-invalid (``incomplete_row``).
* A reading carries one flag; precedence is conflicting duplicate, at or above
  ground, depth range, jump.
* The trailing 24 h median uses earlier readings of the same station from
  ``[t - 24 h, t)``, excluding conflicting, at-or-above-ground and out-of-range
  ones. Jump-flagged readings stay in the reference, so a real step change is
  accepted once it dominates the window.
* "Newer snapshot" means the later file in name order.
"""

from collections import Counter
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

OK = "ok"
AT_OR_ABOVE_GROUND = "suspect_at_or_above_ground"
DEPTH_RANGE = "suspect_depth_range"
JUMP = "suspect_jump"
CONFLICTING = "conflicting_duplicate"
QUALITY_FLAGS = (OK, AT_OR_ABOVE_GROUND, DEPTH_RANGE, JUMP, CONFLICTING)

INCOMPLETE_ROW = "incomplete_row"
BAD_TIMESTAMP = "unparseable_timestamp"
NON_NUMERIC = "non_numeric_value"
SENTINEL = "sentinel_value"
HARD_REASONS = (INCOMPLETE_ROW, BAD_TIMESTAMP, NON_NUMERIC, SENTINEL)

TIMESTAMP_PATTERN = r"\d{2}-\d{2}-\d{4} \d{2}:\d{2}"
TIMESTAMP_FORMAT = "%d-%m-%Y %H:%M"
NUMBER_PATTERN = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"

PARSED_COLUMNS = ["station_id", "measured_at", "depth_m", "source_file", "source_row"]
KEY = ["station_id", "measured_at"]


@dataclass(frozen=True)
class CleaningConfig:
    """Thresholds. ``max_depth_m`` and ``jump_m`` are proposals awaiting approval."""

    version: str = "clean-v1"
    sentinel_abs: float = 1000.0
    max_depth_m: float = 100.0
    jump_m: float = 5.0
    jump_window_hours: int = 24
    duplicate_tolerance_m: float = 0.01

    def as_dict(self) -> dict:
        return asdict(self)


def parse_rows(rows: pd.DataFrame, config: CleaningConfig = CleaningConfig()):
    """Split identified source rows into parsed readings and hard-invalid rows.

    Depth in metres below ground is the negated source value. Timestamps are
    naive and assumed to be IST.
    """
    stamp = rows["measured_at_raw"].str.strip()
    value = rows["value_raw"].str.strip()
    measured_at = pd.to_datetime(
        stamp.where(stamp.str.fullmatch(TIMESTAMP_PATTERN)), format=TIMESTAMP_FORMAT,
        errors="coerce")
    number = pd.to_numeric(value.where(value.str.fullmatch(NUMBER_PATTERN)), errors="coerce")
    number = number.astype("float64")

    reason = np.select(
        [rows["incomplete"].to_numpy(dtype=bool), measured_at.isna().to_numpy(),
         number.isna().to_numpy(), (number.abs() >= config.sentinel_abs).to_numpy()],
        list(HARD_REASONS), default="")
    valid = reason == ""
    parsed = pd.DataFrame({
        "station_id": rows["station_id"].to_numpy()[valid],
        "measured_at": measured_at.to_numpy()[valid],
        "depth_m": 0.0 - number.to_numpy()[valid],  # 0.0 - x avoids negative zero
        "source_file": rows["source_file"].to_numpy()[valid],
        "source_row": rows["source_row"].to_numpy()[valid],
    }, columns=PARSED_COLUMNS)
    rejected = rows[~valid].copy()
    rejected["reject_reason"] = reason[~valid]
    return parsed.reset_index(drop=True), rejected.reset_index(drop=True)


def collapse_duplicates(parsed: pd.DataFrame, config: CleaningConfig = CleaningConfig()):
    """Reduce one file to one reading per station and timestamp.

    Values within the tolerance collapse to their median. Conflicting values
    also keep the median and are marked ``conflicting``.
    Returns ``(readings, conflicts, counts)``.
    """
    repeated = parsed.duplicated(KEY, keep=False)
    single = parsed.loc[~repeated, ["station_id", "measured_at", "depth_m", "source_file"]].copy()
    single["conflicting"] = False
    counts = Counter(duplicate_groups=0, duplicate_rows_removed=0, conflicting_groups=0,
                     conflicting_rows=0)
    conflict_columns = ["station_id", "measured_at", "n_rows", "min_depth_m", "max_depth_m",
                        "median_depth_m", "source_file"]
    if not repeated.any():
        return single.reset_index(drop=True), pd.DataFrame(columns=conflict_columns), counts

    grouped = parsed[repeated].groupby(KEY, sort=True).agg(
        n_rows=("depth_m", "size"), min_depth_m=("depth_m", "min"),
        max_depth_m=("depth_m", "max"), median_depth_m=("depth_m", "median"),
        source_file=("source_file", "first")).reset_index()
    spread = (grouped["max_depth_m"] - grouped["min_depth_m"]).round(6)
    grouped["conflicting"] = spread > config.duplicate_tolerance_m
    counts.update(duplicate_groups=len(grouped),
                  duplicate_rows_removed=int((grouped["n_rows"] - 1).sum()),
                  conflicting_groups=int(grouped["conflicting"].sum()),
                  conflicting_rows=int(grouped.loc[grouped["conflicting"], "n_rows"].sum()))
    collapsed = grouped.rename(columns={"median_depth_m": "depth_m"})
    readings = pd.concat([single, collapsed[single.columns]], ignore_index=True)
    conflicts = grouped.loc[grouped["conflicting"]].reindex(columns=conflict_columns)
    return readings, conflicts.reset_index(drop=True), counts


def merge_snapshots(per_file: list[pd.DataFrame], config: CleaningConfig = CleaningConfig()):
    """Combine files given oldest first; the newer file wins on station and timestamp."""
    combined = pd.concat(per_file, ignore_index=True)
    repeated = combined.duplicated(KEY, keep=False)
    counts = Counter(overlapping_keys=0, revised_keys=0)
    if repeated.any():
        spread = combined[repeated].groupby(KEY)["depth_m"].agg(["min", "max"])
        counts.update(
            overlapping_keys=len(spread),
            revised_keys=int(((spread["max"] - spread["min"]).round(6)
                              > config.duplicate_tolerance_m).sum()))
    merged = combined.drop_duplicates(KEY, keep="last")
    return merged.sort_values(KEY, kind="stable").reset_index(drop=True), counts


def flag_readings(readings: pd.DataFrame,
                  config: CleaningConfig = CleaningConfig()) -> pd.DataFrame:
    """Add ``quality_flag`` and the past-only ``trailing_median_m``.

    The input must hold one reading per station and timestamp.
    """
    frame = readings.sort_values(KEY, kind="stable").reset_index(drop=True)
    if frame.duplicated(KEY).any():
        raise ValueError("readings must be unique per station and timestamp")
    conflicting = frame["conflicting"].to_numpy(dtype=bool)
    ground = (frame["depth_m"] <= 0).to_numpy()
    out_of_range = (frame["depth_m"] > config.max_depth_m).to_numpy()
    eligible = ~(conflicting | ground | out_of_range)

    reference = pd.DataFrame({
        "station_id": frame["station_id"],
        "measured_at": frame["measured_at"],
        "reference": frame["depth_m"].where(eligible),
    })
    window = f"{config.jump_window_hours}h"
    trailing = (reference.groupby("station_id", sort=True)
                .rolling(window, on="measured_at", closed="left", min_periods=1)["reference"]
                .median())
    # The frame is sorted by the group key then time, so the order is unchanged.
    frame["trailing_median_m"] = trailing.to_numpy()
    deviation = (frame["depth_m"] - frame["trailing_median_m"]).abs().round(6)
    jump = eligible & (deviation > config.jump_m).to_numpy()

    frame["quality_flag"] = np.select(
        [conflicting, ground, out_of_range, jump],
        [CONFLICTING, AT_OR_ABOVE_GROUND, DEPTH_RANGE, JUMP], default=OK)
    return frame.drop(columns="conflicting")
