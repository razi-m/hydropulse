"""L0 facts, availability and limitations (TRD section 5.7.3). Isolated: not published.

Two things are kept apart:

* ``assess`` applies only what product requirements and confirmed decisions
  already settle: when L0 cannot be assessed, which facts are shown, the
  explicit unavailable state for the exploitation category, the D-09
  needs-verification state and the limitations. It never returns a stress level,
  because the level table and its thresholds are not approved.
* ``proposed_level`` applies the unapproved table in ``l0`` for diagnostics and
  vectors. Nothing in the pipeline imports either; ``l0_stress`` stays null.

    cd ml
    python -m hydropulse_ml.l0_assessment

writes a one-snapshot diagnostic of the current local publication under
``ml/artifacts/watch_review/``. It changes no publication.
"""

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from . import config, feasibility, l0, watch
from .features import history
from .local_run import _json_text, _write_text
from .quality_run import current_publication, verify_publication

ASSESSMENT_VERSION = "l0-assessment-1"
LABEL = "Borewell stress near this station"
NOT_ASSESSABLE = l0.NOT_ASSESSABLE
LEVEL_WITHHELD = "level_rules_not_approved"
NEEDS_VERIFICATION = "needs_verification"
AVAILABLE, UNAVAILABLE = "available", "unavailable"

# Reasons L0 cannot be assessed, in the order they are reported.
NO_ISSUED_WARNING = "no_issued_warning"
NO_VALID_READING = "no_valid_reading"
ISSUED_INSUFFICIENT = "issued_insufficient_data"
STATION_STALE = "station_stale"
ISSUED_INPUT_STALE = "issued_input_stale"
SEASON_HISTORY_SHORT = "seasonal_history_insufficient"

LIMITATIONS = {
    "near_station_only": "Describes the resting level near one station, never your borewell.",
    "hard_rock": "In fractured hard rock a borewell can weaken long before the level near a "
                 "station suggests it; drawdown and mechanical faults are not covered.",
    "percentile_not_probability": "The seasonal depth percentile ranks one day among few, "
                                  "autocorrelated prior-year days. It is not a probability and "
                                  "says nothing about how large the difference is.",
    "latest_revision_data": "Computed from the latest imported values; source times are read "
                            "as IST, which is not proven.",
    "coordinates_not_confirmed": "The station position is not independently confirmed.",
    "watch_needs_verification": "The observed Watch has not been verified.",
    "exploitation_not_evaluated": "No exploitation category was evaluated; this does not mean "
                                  "the area is safe.",
}


@dataclass(frozen=True)
class SeasonDepth:
    """Where D(t0) sits among prior-year daily medians within 15 days of its day of year.

    Larger depth is deeper, so a high percentile means deeper than most of them.
    """
    percentile: float | None
    reference_n: int
    reference_years: int
    deepest_prior_m: float | None
    excess_over_deepest_m: float | None
    reason: str | None


def season_depth(series: pd.Series, t0) -> SeasonDepth:
    """TRD 5.7.3 percentile with its sample. Uses no day after ``t0``."""
    t0 = pd.Timestamp(t0)
    seen = history(series, t0)
    if seen.empty or pd.isna(seen.get(t0)):
        return SeasonDepth(None, 0, 0, None, None, NO_VALID_READING)
    boundary = pd.Timestamp(t0.year, 1, 1)
    values, years, used = [], set(), set()
    for year in range(seen.index.min().year - 1, t0.year + 1):
        centre = watch._anchor(year, t0.month, t0.day)
        for offset in range(-watch.SEASON_HALF_WINDOW, watch.SEASON_HALF_WINDOW + 1):
            end = centre + pd.Timedelta(days=offset)
            if end >= boundary or end in used:
                continue
            value = seen.get(end)
            if value is not None and pd.notna(value):
                used.add(end)
                values.append(float(value))
                years.add(min(year, t0.year - 1))
    deepest = max(values) if values else None
    excess = None if deepest is None else round(float(seen[t0]) - deepest, 3)
    if len(years) < watch.MIN_REFERENCE_YEARS:
        return SeasonDepth(None, len(values), len(years), deepest, excess, SEASON_HISTORY_SHORT)
    percentile = round(watch.midrank_percentile(float(seen[t0]), values), 1)
    return SeasonDepth(percentile, len(values), len(years), deepest, excess, None)


@dataclass(frozen=True)
class Exploitation:
    """An official category for a verified unit. The assessment year is mandatory."""
    category: str | None = None
    assessment_year: str | None = None
    unit: str | None = None


def exploitation_fact(value: Exploitation | None) -> dict:
    if value is not None and value.category is not None and value.category not in l0.CATEGORIES:
        raise ValueError(f"unknown exploitation category: {value.category}")
    if value is None or value.category is None:
        reason = "no category for a verified unit"
    elif not value.assessment_year:
        reason = "assessment year missing"
    elif not value.unit:
        reason = "assessment unit missing"
    else:
        return {"state": AVAILABLE, **asdict(value), "reason": None}
    return {"state": UNAVAILABLE, "category": None, "assessment_year": None, "unit": None,
            "reason": reason}


@dataclass(frozen=True)
class Assessment:
    station_id: str
    label: str
    availability: str  # NOT_ASSESSABLE or LEVEL_WITHHELD
    level: None        # no level until the level table is approved
    reasons: tuple
    facts: dict
    limitations: tuple

    def as_dict(self) -> dict:
        return {**asdict(self), "reasons": list(self.reasons),
                "limitations": list(self.limitations)}


def assess(station_id: str, warning: dict | None, read_day, last_measured_day=None,
           coord_status: str | None = None, exploitation: Exploitation | None = None,
           verification_state: str | None = None) -> Assessment:
    """L0 availability and facts for one station's issued warning, read on ``read_day``.

    ``warning`` is the issued record (read, never changed). ``last_measured_day``
    is the station's newest valid day now; it defaults to the issued measurement
    day. A Watch is ``needs_verification`` unless a state is passed in; this
    module never produces any other state.
    """
    reasons = []
    record = warning or {}
    status = record.get("status")
    measured = record.get("measurement_day")
    if warning is None:
        reasons.append(NO_ISSUED_WARNING)
    else:
        if status not in (watch.WATCH, watch.NO_UNUSUAL, watch.INSUFFICIENT):
            raise ValueError(f"unknown status: {status}")
        latest = last_measured_day or measured
        if measured is None:
            reasons.append(NO_VALID_READING)
        elif pd.Timestamp(measured) > pd.Timestamp(read_day):
            raise ValueError("the measurement day is after the read day")
        if status == watch.INSUFFICIENT:
            reasons.append(ISSUED_INSUFFICIENT)
        if latest is not None and watch.is_stale(latest, read_day):
            reasons.append(STATION_STALE)
        if measured is not None and watch.is_stale(measured, read_day):
            reasons.append(ISSUED_INPUT_STALE)
        if measured is not None and record.get("season_depth_percentile") is None:
            reasons.append(SEASON_HISTORY_SHORT)

    watching = status == watch.WATCH
    verification = (verification_state or NEEDS_VERIFICATION) if watching else None
    category = exploitation_fact(exploitation)
    facts = {
        "issued_status": status,
        "effective_status": watch.INSUFFICIENT if set(reasons) & {
            NO_ISSUED_WARNING, NO_VALID_READING, ISSUED_INSUFFICIENT, STATION_STALE,
            ISSUED_INPUT_STALE} else status,
        "measurement_day": measured,
        "severity_band": record.get("severity_band") if watching else None,
        "severity_capped": record.get("severity_capped") if watching else None,
        "watch_verification": verification,
        "evidence_band": record.get("evidence_band"),
        "season_depth_percentile": record.get("season_depth_percentile"),
        "latest_depth_m": record.get("latest_depth_m"),
        "coord_status": coord_status,
        "exploitation": category,
    }
    limits = ["near_station_only", "hard_rock", "percentile_not_probability",
              "latest_revision_data"]
    if coord_status != "confirmed":
        limits.append("coordinates_not_confirmed")
    if verification == NEEDS_VERIFICATION:
        limits.append("watch_needs_verification")
    if category["state"] == UNAVAILABLE:
        limits.append("exploitation_not_evaluated")
    return Assessment(station_id, LABEL, NOT_ASSESSABLE if reasons else LEVEL_WITHHELD, None,
                      tuple(reasons), facts, tuple(limits))


def proposed_level(assessment: Assessment) -> dict:
    """The UNAPPROVED table applied to an assessment. Diagnostics only."""
    if assessment.availability == NOT_ASSESSABLE:
        level = NOT_ASSESSABLE
    else:
        facts = assessment.facts
        level = l0.area_stress(facts["effective_status"], facts["severity_band"],
                               facts["season_depth_percentile"],
                               facts["exploitation"]["category"])
    return {"proposal_version": l0.PROPOSAL_VERSION, "approved": False, "level": level}


# --- one-snapshot diagnostic -------------------------------------------------

def _count(values) -> dict:
    result: dict[str, int] = {}
    for value in values:
        result[str(value)] = result.get(str(value), 0) + 1
    return dict(sorted(result.items()))


def snapshot_diagnostic(warnings: list[dict], stations: list[dict],
                        levels: pd.DataFrame, read_day) -> dict:
    """Availability and proposed-level counts for one publication at one read day."""
    lookup = {s["id"]: s for s in stations}
    by_station = dict(tuple(levels.groupby("station_id")))
    rows = []
    for warning in sorted(warnings, key=lambda w: w["station_id"]):
        identifier = warning["station_id"]
        assessment = assess(identifier, warning, read_day,
                            coord_status=lookup[identifier].get("coord_status"))
        detail = None
        if warning.get("measurement_day") and identifier in by_station:
            detail = season_depth(feasibility.calendar_series(by_station[identifier]),
                                  warning["measurement_day"])
        rows.append({
            "station_id": identifier, "availability": assessment.availability,
            "reasons": list(assessment.reasons),
            "status": warning["status"], "severity_band": assessment.facts["severity_band"],
            "season": None if detail is None else asdict(detail),
            "matches_stored_percentile": None if detail is None
            else detail.percentile == warning.get("season_depth_percentile"),
            "proposed_level_unapproved": proposed_level(assessment)["level"],
        })
    assessable = [r for r in rows if r["availability"] == LEVEL_WITHHELD]
    with_percentile = [r for r in rows if r["season"] and r["season"]["percentile"] is not None]
    quiet = [r for r in assessable if r["status"] != watch.WATCH]
    summary = {
        "stations": len(rows),
        "availability": _count(r["availability"] for r in rows),
        "reasons": _count(x for r in rows for x in r["reasons"]),
        "stored_percentile_mismatches": [r["station_id"] for r in rows
                                         if r["matches_stored_percentile"] is False],
        "assessable_percentile_100": sum(r["season"]["percentile"] == 100.0 for r in assessable),
        "assessable_percentile_at_least_90": sum(r["season"]["percentile"] >= 90
                                                 for r in assessable),
        "assessable_reference_years": _count(r["season"]["reference_years"] for r in assessable),
        "assessable_with_fewer_than_10_values": sum(r["season"]["reference_n"] < 10
                                                    for r in assessable),
        "assessable_minimum_reference_n": min((r["season"]["reference_n"] for r in assessable),
                                              default=None),
        "stations_with_a_percentile": len(with_percentile),
        "proposed_levels_unapproved": _count(r["proposed_level_unapproved"] for r in rows),
        "proposed_levels_unapproved_among_assessable": _count(
            r["proposed_level_unapproved"] for r in assessable),
        "proposed_high_from_needs_verification_watch": sum(
            r["proposed_level_unapproved"] == l0.HIGH and r["status"] == watch.WATCH
            for r in rows),
        "assessable_watches_by_severity": _count(
            r["severity_band"] for r in assessable if r["status"] == watch.WATCH),
        "proposed_elevated_without_watch": sum(
            r["proposed_level_unapproved"] == l0.ELEVATED for r in quiet),
    }
    return {"summary": summary, "stations": rows}


def run(publication: Path, output: Path) -> dict:
    checksums = verify_publication(publication)
    tables = publication / "tables"
    load = lambda name: json.loads((tables / name).read_text(encoding="utf-8"))  # noqa: E731
    warnings = load("issued_warnings.json")
    read_day = max(w["issued_at"] for w in warnings)[:10]
    levels = pd.read_csv(tables / "daily_levels.csv", parse_dates=["day"])
    result = {
        "note": "Diagnostic of one publication at its issue day. Levels use the UNAPPROVED "
                "table, are not published, and are not the station-week check of the plan. No "
                "exploitation category was supplied. Percentiles are recomputed from the "
                "3-decimal daily table; stored values use unrounded medians, so a tie can "
                "differ.",
        "assessment_version": ASSESSMENT_VERSION, "publication": publication.name,
        "read_day": read_day, "inputs_sha256": checksums,
        **snapshot_diagnostic(warnings, load("stations.json"), levels, read_day),
    }
    output.mkdir(parents=True, exist_ok=True)
    _write_text(output / "l0_snapshot_diagnostic.json", _json_text(result))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--publication", type=Path, help="publication folder (default: current)")
    args = parser.parse_args(argv)
    publication = args.publication or current_publication(config.ARTIFACTS_ROOT / "publications")
    result = run(publication, config.ARTIFACTS_ROOT / "watch_review")
    json.dump(result["summary"], sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
