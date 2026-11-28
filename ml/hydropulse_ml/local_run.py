"""Local-only run: load the original datasets, identify, validate, build daily levels, audit.

    cd ml
    python -m hydropulse_ml.local_run

Reads HYDROPULSE_RAW_DIR read-only. Writes only under ml/artifacts/.
Makes no network or database connection.
"""

import argparse
import csv
import io
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import audit, config, daily, plots, validation
from .loader import DEFAULT_CHUNK_ROWS, LoadStats, file_md5, iter_chunks, list_source_files
from .stations import StationRegistry

STATION_COLUMNS = ["id", "source_key", "source_name", "display_name", "district",
                   "district_lgd_code", "source_latitude", "source_longitude",
                   "display_latitude", "display_longitude", "coord_status", "coord_source",
                   "coord_note", "is_pilot", "quality_note", "first_measured_at", "last_measured_at"]
ALIAS_COLUMNS = ["source_key", "station_id", "reason"]
REJECTED_COLUMNS = ["source_file", "source_row", "reject_reason", "raw_district", "raw_station",
                    "district_lgd_code", "latitude_raw", "longitude_raw", "measured_at_raw",
                    "value_raw", "incomplete"]
FLAGGED_COLUMNS = ["station_id", "measured_at", "depth_m", "quality_flag", "trailing_median_m",
                   "source_file"]


class OutputLocationError(ValueError):
    """The output directory is not an allowed artifact location."""


def check_output_dir(output_dir: Path, raw_dir: Path, artifacts_root: Path) -> Path:
    output, raw, root = output_dir.resolve(), raw_dir.resolve(), artifacts_root.resolve()
    if output == raw or output.is_relative_to(raw) or raw.is_relative_to(output):
        raise OutputLocationError(f"output directory overlaps the raw dataset directory: {output}")
    if not output.is_relative_to(root):
        raise OutputLocationError(f"output directory must be under {root}: {output}")
    return output


def _write_text(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    os.replace(temporary, path)


def _write_bytes(path: Path, content: bytes) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "wb") as handle:
        handle.write(content)
    os.replace(temporary, path)


def _csv_text(columns: list[str], records: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buffer.getvalue()


def _json_text(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def _frame_text(frame: pd.DataFrame) -> str:
    return frame.to_csv(index=False, lineterminator="\n", float_format="%.3f",
                        date_format="%Y-%m-%d %H:%M")


def _dates(frame: pd.DataFrame, *columns: str) -> pd.DataFrame:
    """Write calendar days without a time of day."""
    return frame.assign(**{c: frame[c].dt.strftime("%Y-%m-%d") for c in columns})


def station_notes(path: Path = config.ML_ROOT / "station_notes.json") -> dict:
    """User-approved data-quality notes by station id."""
    return json.loads(path.read_text(encoding="utf-8"))["stations"]


def audit_targets(path: Path = config.ML_ROOT / "audit_stations.json") -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["stations"]


def write_audit(directory: Path, targets: list[dict], flagged, levels, stations, summary,
                hard_invalid, as_of) -> list[dict]:
    """Write one folder per audited station, plus network-wide threshold evidence."""
    directory.mkdir(parents=True, exist_ok=True)
    audited = []
    for target in targets:
        identifier = audit.resolve_station(stations, target["district"], target["name"])
        if identifier is None:
            audited.append({**target, "station_id": None, "note": "not found in the inputs"})
            continue
        report, tables = audit.station_audit(identifier, flagged, levels, stations, summary, as_of)
        folder = directory / identifier
        folder.mkdir(parents=True, exist_ok=True)
        report["hard_invalid_rows"] = int((hard_invalid["station_id"] == identifier).sum())
        _write_text(folder / "audit.json", _json_text(report))
        _write_text(folder / "readings.csv", _frame_text(tables["readings"][FLAGGED_COLUMNS]))
        _write_text(folder / "flagged_readings.csv",
                    _frame_text(tables["flagged_readings"][FLAGGED_COLUMNS]))
        _write_text(folder / "daily_series.csv",
                    _frame_text(_dates(tables["daily_series"], "day")))
        _write_text(folder / "monthly_coverage.csv", _frame_text(tables["monthly_coverage"]))
        _write_text(folder / "gaps.csv",
                    _frame_text(_dates(tables["gaps"], "gap_start", "gap_end")))
        _write_text(folder / "observed_window_distribution.csv",
                    _frame_text(tables["observed_window_distribution"]))
        _write_bytes(folder / "series.png", plots.station_figure(
            f"{target['name']} ({target['district']}) {identifier}", tables))
        audited.append({**target, "station_id": identifier})
    _write_text(directory / "threshold_evidence.json",
                _json_text(audit.threshold_report(flagged)))
    _write_text(directory / "audited_stations.json", _json_text(audited))
    return audited


def run(raw_dir: Path, output_dir: Path, artifacts_root: Path = config.ARTIFACTS_ROOT,
        chunk_rows: int = DEFAULT_CHUNK_ROWS,
        cleaning: validation.CleaningConfig = validation.CleaningConfig(),
        targets: list[dict] | None = None) -> dict:
    targets = audit_targets() if targets is None else targets
    output = check_output_dir(output_dir, raw_dir, artifacts_root)
    files = list_source_files(raw_dir)

    stats, registry, cache, rejected, inputs = LoadStats(), StationRegistry(), {}, [], []
    per_file, conflicts, hard_invalid, file_counts = [], [], [], {}
    for path in files:
        before = stats.rows_read
        checksum = file_md5(path)
        parts, bad = [], []
        for chunk in iter_chunks(path, stats, chunk_rows=chunk_rows, cache=cache):
            registry.add(chunk.rows)
            rejected.extend(chunk.rejected.to_dict("records"))
            parsed, invalid = validation.parse_rows(chunk.rows, cleaning)
            parts.append(parsed)
            bad.append(invalid)
        parsed = pd.concat(parts, ignore_index=True)
        invalid = pd.concat(bad, ignore_index=True)
        readings, file_conflicts, counts = validation.collapse_duplicates(parsed, cleaning)
        per_file.append(readings)
        conflicts.append(file_conflicts)
        hard_invalid.append(invalid)
        file_counts[path.name] = {
            "rows_parsed": len(parsed),
            "hard_invalid": {r: int((invalid["reject_reason"] == r).sum())
                             for r in validation.HARD_REASONS},
            **counts,
        }
        inputs.append({"file": path.name, "size_bytes": path.stat().st_size, "md5": checksum,
                       "rows": stats.rows_read - before})

    merged, merge_counts = validation.merge_snapshots(per_file, cleaning)
    flagged = validation.flag_readings(merged, cleaning)
    flag_counts = flagged["quality_flag"].value_counts()
    conflicts = pd.concat(conflicts, ignore_index=True)
    hard_invalid = pd.concat(hard_invalid, ignore_index=True)
    quality = (flagged.groupby(["station_id", "quality_flag"]).size()
               .unstack(fill_value=0)
               .reindex(columns=list(validation.QUALITY_FLAGS), fill_value=0)
               .reindex([s["id"] for s in registry.stations()], fill_value=0)
               .rename_axis("station_id").reset_index())
    validation_summary = {
        "cleaning_config": cleaning.as_dict(),
        "files": file_counts,
        "across_files": dict(merge_counts),
        "readings": len(flagged),
        "quality_flags": {f: int(flag_counts.get(f, 0)) for f in validation.QUALITY_FLAGS},
        "readings_without_trailing_reference": int(flagged["trailing_median_m"].isna().sum()),
    }

    stations, summary = registry.stations(), registry.summary()
    # The audit's reference date is the newest measurement in the inputs, not
    # the clock, so that the same files always give the same outputs.
    as_of = flagged["measured_at"].max().normalize()
    levels = daily.daily_levels(flagged, as_of)
    statistics = daily.station_statistics(flagged, levels, [s["id"] for s in stations], as_of)
    found_gaps = daily.gaps(levels)
    coverage = daily.monthly_coverage(levels, as_of)
    measured = statistics.set_index("station_id")
    notes = station_notes()
    for station in stations:
        station["quality_note"] = notes.get(station["id"], {}).get("quality_note")
        for column in ("first_measured_at", "last_measured_at"):
            value = measured.at[station["id"], column]
            station[column] = None if pd.isna(value) else value.strftime("%Y-%m-%dT%H:%M+05:30")

    manifest = {
        "tasks": ["M1A-01", "M1A-02", "M1A-03", "M1A-04"],
        "as_of": as_of.strftime("%Y-%m-%d"),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "inputs": inputs,
        "rows_read": stats.rows_read,
        "rows_identified": stats.rows_identified,
        "rows_incomplete": stats.rows_incomplete,
        "blank_lines_skipped": stats.blank_lines_skipped,
        "rows_rejected": dict(stats.rows_rejected),
        "decode_fallback_bytes": stats.decode_fallback_bytes,
        "rows_with_replacement_character": stats.rows_with_replacement_character,
        "stations": len(stations),
        "stations_without_valid_reading": int((statistics["valid_days"] == 0).sum()),
        "stations_stale_at_as_of": int(statistics["is_stale"].sum()),
        "station_days": len(levels),
        "stations_with_multiple_raw_variants": sum(len(s["raw_variants"]) > 1 for s in summary),
    }

    identity_dir, validation_dir = output / "identity", output / "validation"
    daily_dir = output / "daily"
    for directory in (identity_dir, validation_dir, daily_dir):
        directory.mkdir(parents=True, exist_ok=True)
    _write_text(identity_dir / "stations.csv", _csv_text(STATION_COLUMNS, stations))
    _write_text(identity_dir / "station_aliases.csv",
                _csv_text(ALIAS_COLUMNS, registry.aliases()))
    _write_text(identity_dir / "station_summary.json", _json_text(summary))
    _write_text(identity_dir / "rejected_rows.csv", _csv_text(REJECTED_COLUMNS, rejected))
    _write_text(validation_dir / "validation_summary.json", _json_text(validation_summary))
    _write_text(validation_dir / "hard_invalid_rows.csv", _frame_text(
        hard_invalid.reindex(columns=["station_id", *REJECTED_COLUMNS])))
    _write_text(validation_dir / "flagged_readings.csv", _frame_text(
        flagged.loc[flagged["quality_flag"] != validation.OK, FLAGGED_COLUMNS]))
    _write_text(validation_dir / "conflicting_duplicates.csv", _frame_text(conflicts))
    _write_text(validation_dir / "station_quality.csv", _frame_text(quality))
    _write_text(daily_dir / "daily_levels.csv", _frame_text(_dates(levels, "day")))
    _write_text(daily_dir / "station_statistics.csv", _frame_text(
        _dates(statistics, "longest_gap_start", "longest_gap_end")))
    _write_text(daily_dir / "gaps.csv", _frame_text(_dates(found_gaps, "gap_start", "gap_end")))
    _write_text(daily_dir / "monthly_coverage.csv", _frame_text(coverage))
    manifest["audited_stations"] = write_audit(
        output / "audit", targets, flagged, levels, stations, summary, hard_invalid, as_of)
    _write_text(output / "load_manifest.json", _json_text(manifest))
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-subdir", default="",
                        help="directory under ml/artifacts/ (default: ml/artifacts itself)")
    args = parser.parse_args(argv)
    manifest = run(config.raw_dir(), config.ARTIFACTS_ROOT / args.output_subdir)
    json.dump(manifest, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
