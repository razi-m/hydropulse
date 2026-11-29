"""Read, validate and clean the pilot stations' readings, and apply batch gates.

Reuses the M1A loader, validation and daily-series code. Source files are only
read. Cleaning acts per station, so restricting to pilot stations gives the same
results as the full run.
"""

from collections import Counter
from dataclasses import dataclass

import pandas as pd

from . import _ml  # noqa: F401
from hydropulse_ml import daily, validation
from hydropulse_ml.identity import normalize_district
from hydropulse_ml.loader import LoadStats, iter_chunks
from hydropulse_ml.stations import StationRegistry

from .sources import Source


@dataclass
class Ingest:
    stations: list          # pilot station records (Schema 3.1), including excluded ones
    readings: pd.DataFrame  # flagged readings of pilot stations, with ``source_file``
    daily: pd.DataFrame
    snapshots: list         # one dict per source with its measured facts
    counts: dict
    present: set            # pilot station ids in the newest file
    as_of: pd.Timestamp     # newest measurement day in the inputs
    latest_measured_at: pd.Timestamp


def _coordinate_status(stations: list) -> dict:
    """Schema section 6: a position shared (4 dp) by different series is a conflict."""
    key = {s["id"]: (f"{float(s['source_latitude']):.4f}",
                     f"{float(s['source_longitude']):.4f}") for s in stations}
    holders: dict = {}
    for station in stations:
        holders.setdefault(key[station["id"]], []).append(station)
    result = {}
    for station in stations:
        others = [o for o in holders[key[station["id"]]] if o["id"] != station["id"]]
        if others:
            names = ", ".join(sorted(f"{o['display_name']} ({o['district'].title()})"
                                     for o in others))
            result[station["id"]] = (
                "conflict", f"Shares source coordinates with {names}, a different series")
        else:
            result[station["id"]] = ("unverified", "Location not yet verified")
    return result


PLAUSIBLE_NOTE = ("Plausible, not confirmed: the same publisher's two services agree and the "
                  "position lies in the stated district. The exact well position is not "
                  "independently verified.")


def apply_coordinates(station: dict, decisions: dict) -> None:
    """Apply an approved classification, only to the exact position it was made for."""
    decision = decisions.get(station["id"])
    if decision is None or station["coord_status"] != "unverified":
        return  # a shared position stays a conflict whatever an older decision says
    position = (f"{float(station['source_latitude']):.4f}",
                f"{float(station['source_longitude']):.4f}")
    if position != (decision["source_latitude"], decision["source_longitude"]):
        return
    station["coord_status"] = "plausible"
    station["coord_source"] = (
        f"Position as published by the source; India-WRIS station {decision['station_code']} "
        "(same publisher); district boundary check")
    station["coord_note"] = PLAUSIBLE_NOTE


def ingest(sources: list[Source], pilot_districts: list, notes: dict,
           cleaning: validation.CleaningConfig = validation.CleaningConfig(),
           coordinates: dict | None = None) -> Ingest:
    pilot_districts = {normalize_district(d) for d in pilot_districts}
    registry, cache, files = StationRegistry(), {}, []
    for source in sources:
        stats, parts, bad, rows, newest = LoadStats(), [], [], 0, []
        ids: set = set()
        for chunk in iter_chunks(source.path, stats, cache=cache):
            registry.add(chunk.rows)
            wanted = chunk.rows["raw_district"].str.strip().str.upper().isin(pilot_districts)
            parsed, _ = validation.parse_rows(chunk.rows[~wanted], cleaning)
            if len(parsed):
                newest.append(parsed["measured_at"].max())
            parsed, rejected = validation.parse_rows(chunk.rows[wanted], cleaning)
            if len(parsed):
                newest.append(parsed["measured_at"].max())
            parts.append(parsed)
            bad.append(rejected)
            rows += int(wanted.sum())
            ids.update(chunk.rows.loc[wanted, "station_id"])
        if not newest:
            raise ValueError(f"{source.path.name}: no parseable reading")
        parsed = pd.concat(parts, ignore_index=True)
        readings, _, duplicates = validation.collapse_duplicates(parsed, cleaning)
        rejected = pd.concat(bad, ignore_index=True)
        files.append({
            "source": source, "readings": readings, "ids": ids, "pilot_rows": rows,
            "first": parsed["measured_at"].min(), "latest": max(newest),
            "hard_invalid": Counter(rejected["reject_reason"]), "duplicates": duplicates,
            "rows_read": stats.rows_read,
        })
    # Oldest period first: on the same station and time the later file wins.
    files.sort(key=lambda f: (f["latest"], f["source"].resource_id))
    merged, merge_counts = validation.merge_snapshots([f["readings"] for f in files], cleaning)
    flagged = validation.flag_readings(merged, cleaning)
    latest = max(f["latest"] for f in files)
    as_of = latest.normalize()
    levels = daily.daily_levels(flagged, as_of)

    everyone = registry.stations()
    status = _coordinate_status(everyone)
    stations = []
    for station in everyone:
        if station["district"] not in pilot_districts:
            continue
        note = notes.get(station["id"], {})
        station["coord_status"], station["coord_note"] = status[station["id"]]
        station["is_pilot"] = not note.get("pilot_excluded", False)
        # Only wording written for the public is published.
        station["quality_note"] = note.get("public_note")
        apply_coordinates(station, coordinates or {})
        stations.append(station)
    pilot = {s["id"] for s in stations if s["is_pilot"]}

    flags = flagged["quality_flag"].value_counts()
    hard = sum((f["hard_invalid"] for f in files), Counter())
    counts = {
        "rows_read": sum(f["rows_read"] for f in files),
        "pilot_rows": sum(f["pilot_rows"] for f in files),
        "ok": int(flags.get(validation.OK, 0)),
        "suspect": {k: int(flags.get(k, 0)) for k in validation.QUALITY_FLAGS
                    if k != validation.OK},
        "hard_invalid": {k: int(hard.get(k, 0)) for k in validation.HARD_REASONS},
        "duplicates": {
            "collapsed": sum(f["duplicates"]["duplicate_rows_removed"] for f in files),
            "conflicting": sum(f["duplicates"]["conflicting_groups"] for f in files),
            "revised_across_files": int(merge_counts["revised_keys"]),
        },
        "stations_present": len(files[-1]["ids"] & pilot),
        "stations_missing": len(pilot - files[-1]["ids"]),
    }
    snapshots = [{
        "source": f["source"], "latest_measured_at": f["latest"],
        "pilot_rows": f["pilot_rows"], "hard_invalid_rows": sum(f["hard_invalid"].values()),
    } for f in files]
    return Ingest(stations, flagged, levels, snapshots, counts, files[-1]["ids"] & pilot,
                  as_of, latest)


def quality_gates(result: Ingest, previous: dict | None, limits: dict) -> dict:
    """TRD section 4 step 5. ``previous`` is the current publication's gate facts."""
    rows = result.counts["pilot_rows"]
    hard = sum(result.counts["hard_invalid"].values())
    share = hard / rows if rows else 1.0
    gates = {"hard_invalid_share": {
        "value": round(share, 6), "limit": limits["max_hard_invalid_share"],
        "passed": share <= limits["max_hard_invalid_share"]}}
    if previous:
        before = set(previous["present"])
        missing = len(before - result.present) / len(before) if before else 0.0
        gates["missing_station_share"] = {
            "value": round(missing, 6), "limit": limits["max_missing_station_share"],
            "passed": missing <= limits["max_missing_station_share"]}
        latest = result.latest_measured_at.isoformat()
        gates["latest_measurement_not_backwards"] = {
            "value": latest, "limit": previous["latest_measured_at"],
            "passed": latest >= previous["latest_measured_at"]}
    return gates
