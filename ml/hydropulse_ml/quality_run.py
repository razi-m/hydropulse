"""Station quality screening of the current local publication. Evidence only.

    cd ml
    python -m hydropulse_ml.quality_run

Reads the publication tables (checksums verified), the original datasets named by
the publication's source snapshots (read-only, MD5 verified) for duplicate and
precision evidence, and, if present, the M1A identity and validation artifacts.
Writes only under ``ml/artifacts/``. Reads no ``.env`` file and makes no network
or database connection. The same inputs give byte-identical outputs.
"""

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

from . import audit, config, feasibility, quality, validation, watch
from .loader import LoadStats, file_md5, iter_chunks
from .local_run import _csv_text, _json_text, _write_text, check_output_dir

TABLES = ("readings.csv", "daily_levels.csv", "stations.json", "issued_warnings.json",
          "station_aliases.json", "source_snapshots.json")


class InputError(RuntimeError):
    """An input is missing or does not match its recorded checksum."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def current_publication(root: Path) -> Path:
    index = json.loads((root / "index.json").read_text(encoding="utf-8"))
    folder = next(p["folder"] for p in index["publications"]
                  if p["publication_id"] == index["current"])
    return root / "publications" / folder


def verify_publication(folder: Path) -> dict:
    """Checksums of the tables read here, checked against ``SHA256SUMS``."""
    expected = {}
    for line in (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        expected[name.strip()] = digest
    found = {}
    for name in TABLES:
        key = f"tables/{name}"
        digest = sha256(folder / key)
        if expected.get(key) != digest:
            raise InputError(f"{key} does not match SHA256SUMS")
        found[key] = digest
    return found


def local_time(values: pd.Series) -> pd.Series:
    """Publication timestamps carry +05:30; the cleaning code works on the naive clock."""
    if not values.str.endswith("+05:30").all():
        raise InputError("unexpected timestamp offset in the publication")
    return pd.to_datetime(values.str.slice(0, 19), format="%Y-%m-%dT%H:%M:%S")


def raw_evidence(files: list[tuple[Path, str]], pilot_ids: set):
    """Per pilot station: source value strings and duplicate counts, from the originals."""
    stats, cache = LoadStats(), {}
    values: dict[str, list] = {}
    duplicates: dict[str, dict] = {}
    hard: dict[str, int] = {}
    checksums = []
    for path, expected in files:
        found = file_md5(path)
        if found != expected:
            raise InputError(f"{path.name}: MD5 differs from the publication's source snapshot")
        checksums.append({"file": path.name, "md5": found})
        parts = []
        for chunk in iter_chunks(path, stats, cache=cache):
            rows = chunk.rows[chunk.rows["station_id"].isin(pilot_ids)]
            if rows.empty:
                continue
            parsed, invalid = validation.parse_rows(rows)
            for station, count in invalid["station_id"].value_counts().items():
                hard[station] = hard.get(station, 0) + int(count)
            valid = rows[~rows["source_row"].isin(invalid["source_row"])]
            for station, group in valid.groupby("station_id")["value_raw"]:
                values.setdefault(station, []).extend(group.str.strip().tolist())
            parts.append(parsed[["station_id", "measured_at", "depth_m"]])
        if parts:
            for station, group in pd.concat(parts, ignore_index=True).groupby("station_id"):
                total = duplicates.setdefault(station, {})
                for key, value in quality.duplicate_metrics(group).items():
                    total[key] = total.get(key, 0) + value
    return values, duplicates, hard, checksums


def neighbour_context(identifier: str, t0, stations: dict, series: dict,
                      count: int) -> list[dict]:
    """The nearest pilot series on the same day. Context only: positions are unverified."""
    point = lambda s: (float(s["source_latitude"]), float(s["source_longitude"]))  # noqa: E731
    lat, lon = point(stations[identifier])
    nearest = sorted((audit.distance_km(lat, lon, *point(stations[other])), other)
                     for other in series if other != identifier)[:count]
    result = []
    for distance, other in nearest:
        row = {"station_id": other, "name": stations[other]["display_name"],
               "distance_km_unverified": round(distance, 2)}
        values = series[other].loc[:t0]
        if values.empty or values.index[-1] != t0 or pd.isna(values.iloc[-1]):
            row["state"] = "no daily level on this day"
        else:
            observed = watch.observed_trigger(values, t0)
            row.update(state=observed.trigger.state,
                       change_m=quality.rounded(observed.trigger.change_m, 3),
                       percentile=quality.rounded(observed.trigger.percentile, 1),
                       reason=observed.trigger.reason)
        result.append(row)
    return result


def station_rows(stations: list[dict], readings: pd.DataFrame, levels: pd.DataFrame,
                 as_of, raw=None, variants=None, candidates=()):
    """One metrics-and-flags row per pilot station. Returns ``(rows, alias pairs, series)``."""
    values, duplicates, hard = raw if raw else ({}, {}, {})
    pilot = sorted((s for s in stations if s["is_pilot"]), key=lambda s: s["id"])
    ids = [s["id"] for s in pilot]
    by_readings = dict(tuple(readings.groupby("station_id")))
    by_levels = dict(tuple(levels.groupby("station_id")))
    empty_levels = levels.iloc[0:0]
    series = {i: feasibility.calendar_series(by_levels.get(i, empty_levels)) for i in ids}
    wide = pd.DataFrame({i: s for i, s in series.items() if len(s)})
    if len(wide):
        wide = wide.reindex(pd.date_range(wide.index.min(), wide.index.max(), freq="D"))
    pairs = quality.series_aliases(wide) if len(wide) else []
    names = quality.metadata_aliases(stations, ids)
    rows = []
    for station in pilot:
        identifier = station["id"]
        own = by_readings.get(identifier, readings.iloc[0:0])
        row = {
            "station_id": identifier, "display_name": station["display_name"],
            "district": station["district"], "coord_status": station["coord_status"],
            "coord_note": station.get("coord_note"),
            "quality_note": station.get("quality_note"),
            "district_lgd_code": station.get("district_lgd_code"),
            "source_latitude": station["source_latitude"],
            "source_longitude": station["source_longitude"],
            "raw_spelling_variants": (variants or {}).get(identifier),
            "m1br_candidate": identifier in candidates,
        }
        row.update(quality.coverage_metrics(series[identifier], as_of)
                   if len(series[identifier]) else
                   {"valid_days": 0, "is_stale": True, "days_since_last": None})
        if len(own):
            row.update(quality.flag_metrics(own, as_of))
            row.update(quality.repeat_metrics(own, as_of))
            row.update(quality.sampling_metrics(own, as_of))
        if len(series[identifier]):
            row.update(quality.plateau_metrics(by_levels[identifier], as_of))
            row.update(quality.step_metrics(series[identifier], as_of))
            row.update(quality.seasonal_metrics(series[identifier]))
        if identifier in values:
            row.update(quality.precision_metrics(values[identifier]))
        if raw:
            row.update(duplicates.get(identifier, {}))
            row["hard_invalid_rows"] = hard.get(identifier, 0)
        row.update(names[identifier])
        row["related_series"] = sorted(
            p["station_b"] if p["station_a"] == identifier else p["station_a"]
            for p in pairs if identifier in (p["station_a"], p["station_b"]))
        row["screening_flags"] = quality.screening_flags(row)
        rows.append(row)
    return rows, pairs, series


def _csv_rows(rows: list[dict]) -> str:
    columns = list(dict.fromkeys(k for row in rows for k in row))
    flat = [{k: (";".join(map(str, v)) if isinstance(v, list) else v) for k, v in row.items()}
            for row in rows]
    return _csv_text(columns, flat)


def run(publication: Path, output: Path, raw_dir: Path | None = None,
        identity_dir: Path | None = None, candidates_path: Path | None = None,
        artifacts_root: Path = config.ARTIFACTS_ROOT) -> dict:
    checksums = verify_publication(publication)
    tables = publication / "tables"
    load = lambda name: json.loads((tables / name).read_text(encoding="utf-8"))  # noqa: E731
    manifest = json.loads((publication / "manifest.json").read_text(encoding="utf-8"))
    as_of = pd.Timestamp(manifest["as_of"])
    stations = load("stations.json")
    warnings = load("issued_warnings.json")
    snapshots = load("source_snapshots.json")
    files = [(raw_dir / Path(s["local_path"]).name if raw_dir else Path(s["local_path"]),
              s["md5"]) for s in snapshots]
    files.sort(key=lambda f: f[0].name)
    output = check_output_dir(output, files[0][0].parent, artifacts_root)

    readings = pd.read_csv(tables / "readings.csv",
                           usecols=["station_id", "measured_at", "depth_m", "quality_flag"],
                           dtype={"station_id": "category", "quality_flag": "category",
                                  "measured_at": "str"})
    readings["measured_at"] = local_time(readings["measured_at"])
    readings["station_id"] = readings["station_id"].astype(str)
    readings["quality_flag"] = readings["quality_flag"].astype(str)
    levels = pd.read_csv(tables / "daily_levels.csv", parse_dates=["day"])

    optional = {}
    variants, candidates = None, ()
    if identity_dir and (identity_dir / "station_summary.json").is_file():
        path = identity_dir / "station_summary.json"
        variants = {s["station_id"]: len(s["raw_variants"])
                    for s in json.loads(path.read_text(encoding="utf-8"))}
        # The identity table covers all stations, not only the published ones.
        optional["identity/station_summary.json"] = sha256(path)
    all_stations = stations
    if identity_dir and (identity_dir / "stations.csv").is_file():
        path = identity_dir / "stations.csv"
        with open(path, encoding="utf-8", newline="") as handle:
            known = {s["id"] for s in stations}
            others = [{**s, "is_pilot": False} for s in csv.DictReader(handle)
                      if s["id"] not in known]
        all_stations = stations + others
        optional["identity/stations.csv"] = sha256(path)
    if candidates_path and candidates_path.is_file():
        candidates = {s["station_id"] for s in
                      json.loads(candidates_path.read_text(encoding="utf-8"))["stations"]}
        optional["research/candidates.json"] = sha256(candidates_path)

    pilot_ids = {s["id"] for s in stations if s["is_pilot"]}
    values, duplicates, hard, raw_checksums = raw_evidence(files, pilot_ids)
    rows, pairs, series = station_rows(all_stations, readings, levels, as_of,
                                       raw=(values, duplicates, hard), variants=variants,
                                       candidates=candidates)
    by_id = {r["station_id"]: r for r in rows}
    mismatched = [r["station_id"] for r in rows
                  if r.get("values") is not None and r.get("readings") is not None
                  and r["values"] - r.get("duplicate_rows_removed", 0) != r["readings"]]

    lookup = {s["id"]: s for s in stations}
    reviews = []
    watches = sorted((w for w in warnings if w["status"] == watch.WATCH),
                     key=lambda w: w["station_id"])
    for warning in watches:
        identifier = warning["station_id"]
        t0 = pd.Timestamp(warning["measurement_day"])
        review = quality.watch_review(
            warning, readings[readings["station_id"] == identifier], series[identifier],
            by_id[identifier],
            neighbour_context(identifier, t0, lookup, {i: s for i, s in series.items() if len(s)},
                              quality.THRESHOLDS["neighbours"]))
        review["name"] = lookup[identifier]["display_name"]
        review["district"] = lookup[identifier]["district"]
        review["m1br_candidate"] = identifier in candidates
        reviews.append(review)

    flag_counts: dict[str, int] = {}
    for row in rows:
        for flag in row["screening_flags"]:
            flag_counts[flag] = flag_counts.get(flag, 0) + 1
    summary = {
        "note": "Screening heuristics, not approved thresholds. No station or Watch is "
                "verified. No forecast or model error was computed. Levels of all periods, "
                "including 2026, were inspected descriptively.",
        "as_of": manifest["as_of"],
        "publication": publication.name,
        "inputs": {"publication_sha256": checksums, "raw_md5": raw_checksums,
                   "optional_sha256": optional},
        "thresholds_unapproved": quality.THRESHOLDS,
        "pilot_stations": len(rows),
        "stations_with_no_flag": sum(not r["screening_flags"] for r in rows),
        "flag_counts": dict(sorted(flag_counts.items())),
        "raw_to_publication_count_mismatches": mismatched,
        "related_series_pairs": pairs,
        "watch_classifications": {r["station_id"]: r["classification"] for r in reviews},
    }
    output.mkdir(parents=True, exist_ok=True)
    _write_text(output / "station_quality.csv", _csv_rows(rows))
    _write_text(output / "station_quality.json", _json_text(rows))
    _write_text(output / "watch_review.json", _json_text(
        {"note": summary["note"], "inputs": summary["inputs"], "watches": reviews}))
    _write_text(output / "quality_summary.json", _json_text(summary))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--publication", type=Path, help="publication folder (default: current)")
    parser.add_argument("--raw-dir", type=Path,
                        help="originals (default: paths in the publication's source snapshots)")
    parser.add_argument("--output-subdir", default="quality")
    args = parser.parse_args(argv)
    publication = args.publication or current_publication(config.ARTIFACTS_ROOT / "publications")
    summary = run(publication, config.ARTIFACTS_ROOT / args.output_subdir, raw_dir=args.raw_dir,
                  identity_dir=config.ARTIFACTS_ROOT / "identity",
                  candidates_path=config.ML_ROOT / "research" / "candidates.json")
    brief = {k: summary[k] for k in ("pilot_stations", "stations_with_no_flag", "flag_counts",
                                     "raw_to_publication_count_mismatches",
                                     "watch_classifications")}
    json.dump(brief, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())