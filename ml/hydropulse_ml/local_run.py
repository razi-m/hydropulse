"""Local-only run: load the original datasets and build station identity.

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

from . import config
from .loader import DEFAULT_CHUNK_ROWS, LoadStats, file_md5, iter_chunks, list_source_files
from .stations import StationRegistry

STATION_COLUMNS = ["id", "source_key", "source_name", "display_name", "district",
                   "district_lgd_code", "source_latitude", "source_longitude",
                   "display_latitude", "display_longitude", "coord_status", "coord_source",
                   "coord_note", "is_pilot"]
ALIAS_COLUMNS = ["source_key", "station_id", "reason"]
REJECTED_COLUMNS = ["source_file", "source_row", "reject_reason", "raw_district", "raw_station",
                    "district_lgd_code", "latitude_raw", "longitude_raw", "measured_at_raw",
                    "value_raw"]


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


def _csv_text(columns: list[str], records: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buffer.getvalue()


def _json_text(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def run(raw_dir: Path, output_dir: Path, artifacts_root: Path = config.ARTIFACTS_ROOT,
        chunk_rows: int = DEFAULT_CHUNK_ROWS) -> dict:
    output = check_output_dir(output_dir, raw_dir, artifacts_root)
    files = list_source_files(raw_dir)

    stats, registry, cache, rejected, inputs = LoadStats(), StationRegistry(), {}, [], []
    for path in files:
        before = stats.rows_read
        checksum = file_md5(path)
        for chunk in iter_chunks(path, stats, chunk_rows=chunk_rows, cache=cache):
            registry.add(chunk.rows)
            rejected.extend(chunk.rejected.to_dict("records"))
        inputs.append({"file": path.name, "size_bytes": path.stat().st_size, "md5": checksum,
                       "rows": stats.rows_read - before})

    stations, summary = registry.stations(), registry.summary()
    manifest = {
        "task": "M1A-01",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "inputs": inputs,
        "rows_read": stats.rows_read,
        "rows_identified": stats.rows_identified,
        "rows_rejected": dict(stats.rows_rejected),
        "decode_fallback_bytes": stats.decode_fallback_bytes,
        "rows_with_replacement_character": stats.rows_with_replacement_character,
        "stations": len(stations),
        "stations_with_multiple_raw_variants": sum(len(s["raw_variants"]) > 1 for s in summary),
    }

    output.mkdir(parents=True, exist_ok=True)
    _write_text(output / "stations.csv", _csv_text(STATION_COLUMNS, stations))
    _write_text(output / "station_aliases.csv", _csv_text(ALIAS_COLUMNS, registry.aliases()))
    _write_text(output / "station_summary.json", _json_text(summary))
    _write_text(output / "rejected_rows.csv", _csv_text(REJECTED_COLUMNS, rejected))
    _write_text(output / "load_manifest.json", _json_text(manifest))
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-subdir", default="identity",
                        help="directory under ml/artifacts/ (default: identity)")
    args = parser.parse_args(argv)
    manifest = run(config.raw_dir(), config.ARTIFACTS_ROOT / args.output_subdir)
    json.dump(manifest, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
