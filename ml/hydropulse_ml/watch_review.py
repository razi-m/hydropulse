"""Reading-level review of the issued Watches and their verification status.

    cd ml
    python -m hydropulse_ml.watch_review

Reads the current local publication (checksums verified), reading-level rows of
the Watch stations only (in chunks), and the coordinate verification table if
present. Writes only under ``ml/artifacts/watch_review/``. Descriptive: no
forecast or model error is computed. Every "alternative" is a DIAGNOSTIC that
never changes the issued record, the Watch rule or the publication. Every
numeric verification criterion is a PROPOSAL. No code path marks a Watch as
verified (decision D-09). The same inputs give byte-identical outputs.
"""

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

from . import config, daily, feasibility, quality, watch
from .local_run import _json_text, _write_text
from .quality_run import current_publication, local_time, sha256, verify_publication
from .validation import OK

REVIEW_VERSION = "watch-review-1"
CRITERIA_VERSION = "watch-verification-proposal-1"
NEEDS_VERIFICATION = "needs_verification"
MET, NOT_MET, NOT_AVAILABLE, PENDING_HUMAN = (
    "met", "not_met", "not_available", "pending_human")
DIAGNOSTIC = "diagnostic only; the issued record and the Watch rule are unchanged"
CHUNK_ROWS = 100_000

# Every number here is a PROPOSAL, not an approved threshold.
PROPOSED = {
    "min_ok_readings_endpoint_day": 2,
    "stricter_ok_readings_diagnostic": 3,
    "later_complete_days_still_unusual": 1,
    "complete_day_ok_readings": 4,
    "max_missing_days_in_window": 0,
    "max_flagged_share_in_window": 0.05,
    "max_single_step_share": 0.7,
    "max_identical_run_days": 7.0,
    "min_reference_years": 3,
    "min_reference_values": 20,
    "local_observation_within_days": 7,
    "days_ended_earlier": 1,
}

CRITERIA = (
    # id, dimension, numeric, text
    ("DQ1", "data_quality", False,
     "The issued observed trigger reproduces from the checksummed readings."),
    ("DQ2", "data_quality", True,
     "The latest day has at least {min_ok_readings_endpoint_day} ok readings."),
    ("DQ3", "data_quality", True,
     "The baseline day has at least {min_ok_readings_endpoint_day} ok readings."),
    ("DQ4", "data_quality", True,
     "Still unusual using only days with at least {min_ok_readings_endpoint_day} ok readings."),
    ("DQ5", "data_quality", True,
     "Still unusual when the window ends {days_ended_earlier} calendar day earlier."),
    ("DQ6", "data_quality", True,
     "Still unusual on at least {later_complete_days_still_unusual} later day with "
     "{complete_day_ok_readings} ok readings (next refresh)."),
    ("DQ7", "data_quality", True,
     "At most {max_missing_days_in_window} missing days from baseline to latest day."),
    ("DQ8", "data_quality", True,
     "Flagged readings are at most {max_flagged_share_in_window} of the window's readings."),
    ("DQ9", "data_quality", True,
     "No single daily step is {max_single_step_share} or more of the change."),
    ("DQ10", "data_quality", True,
     "No identical-value run of {max_identical_run_days} days or more in the last 90 days."),
    ("DQ11", "data_quality", True,
     "The reference has at least {min_reference_years} prior years and "
     "{min_reference_values} values."),
    ("DQ12", "data_quality", False,
     "Each prior year can be left out with the remaining sample still eligible and the "
     "change still unusual."),
    ("CO1", "coordinates", False,
     "Coordinates are confirmed by a cited independent source (TRD 5.1)."),
    ("LE1", "local_conditions", True,
     "An independent local water-level observation within {local_observation_within_days} days "
     "of the measurement day supports a decline."),
    ("LE2", "local_conditions", False,
     "The data owner or a field check reports no sensor, maintenance or processing cause."),
    ("HS1", "human_signoff", False,
     "A named person records outcome, date, evidence references and the evidence fingerprint."),
)


def canonical_sha256(value) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_station_readings(path: Path, station_ids, chunk_rows: int = CHUNK_ROWS) -> pd.DataFrame:
    """Reading-level rows of the named stations only, read in chunks."""
    wanted, parts = set(station_ids), []
    columns = ["station_id", "measured_at", "depth_m", "quality_flag"]
    for chunk in pd.read_csv(path, usecols=columns, chunksize=chunk_rows,
                             dtype={"station_id": "str", "measured_at": "str",
                                    "quality_flag": "str"}):
        parts.append(chunk[chunk["station_id"].isin(wanted)])
    result = pd.concat(parts, ignore_index=True)
    result["measured_at"] = local_time(result["measured_at"])
    return result.sort_values(["station_id", "measured_at"], kind="stable").reset_index(drop=True)


def ok_counts(readings: pd.DataFrame) -> pd.Series:
    ok = readings[readings["quality_flag"] == OK]
    return ok.groupby(ok["measured_at"].dt.normalize()).size()


def _number(value, digits=3):
    return quality.rounded(value, digits)


def _alternative(name: str, series: pd.Series, limit) -> dict:
    """The unchanged rule on ``series``, ending at its last valid day up to ``limit``."""
    limit = pd.Timestamp(limit)
    valid = series.loc[:limit].dropna()
    if valid.empty:
        return {"name": name, "end_day": None, "state": watch.UNAVAILABLE,
                "reason": "no day left"}
    end = valid.index[-1]
    observed = watch.observed_trigger(series, end)
    trigger = observed.trigger
    raw_change = raw_baseline = None
    for offset in watch.BASELINE_OFFSETS:
        day = end - pd.Timedelta(days=watch.HORIZON_DAYS - offset)
        if pd.notna(series.get(day, float("nan"))):
            raw_baseline, raw_change = day, float(series[end] - series[day])
            break
    return {
        "name": name, "end_day": quality.day_text(end),
        "baseline_day": quality.day_text(raw_baseline),
        "change_m": _number(raw_change), "state": trigger.state,
        "percentile": _number(trigger.percentile, 1), "reference_n": trigger.reference_n,
        "reference_years": trigger.reference_years, "severity_band": trigger.severity_band,
        "window_valid_days": observed.window_valid_days, "reason": trigger.reason,
    }


def alternatives(readings: pd.DataFrame, series: pd.Series, t0) -> dict:
    """Diagnostic recomputations of the observed change."""
    t0 = pd.Timestamp(t0)
    counts = ok_counts(readings).reindex(series.index, fill_value=0)
    results = [_alternative("as_issued_control", series, t0)]
    for minimum in (PROPOSED["min_ok_readings_endpoint_day"],
                    PROPOSED["stricter_ok_readings_diagnostic"]):
        # The filter applies to the window and to the reference alike.
        results.append(_alternative(f"days_with_at_least_{minimum}_ok_readings",
                                    series.where(counts >= minimum), t0))
    earlier = t0 - pd.Timedelta(days=PROPOSED["days_ended_earlier"])
    results.append(_alternative("ends_one_day_earlier", series.loc[:earlier], earlier))
    for item in results:
        item["end_days_before_issued"] = None if item["end_day"] is None else \
            (t0 - pd.Timestamp(item["end_day"])).days
    return {"note": DIAGNOSTIC, "results": results}


def same_clock_changes(readings: pd.DataFrame, baseline, t0) -> list[dict]:
    """Raw change between readings recorded at the same clock time on both end days."""
    ok = readings[readings["quality_flag"] == OK]
    day = ok["measured_at"].dt.normalize()
    pick = lambda d: ok[day == pd.Timestamp(d)].set_index(  # noqa: E731
        ok[day == pd.Timestamp(d)]["measured_at"].dt.strftime("%H:%M"))["depth_m"]
    first, last = pick(baseline), pick(t0)
    return [{"clock": clock, "change_m": _number(last[clock] - first[clock])}
            for clock in sorted(set(first.index) & set(last.index))]


def abrupt_detail(readings: pd.DataFrame, series: pd.Series, baseline, t0) -> dict:
    """Reading-to-reading steps in the window against the last 90 days."""
    baseline, t0 = pd.Timestamp(baseline), pd.Timestamp(t0)
    end = t0 + pd.Timedelta(days=1)
    ok = readings[(readings["quality_flag"] == OK) & (readings["measured_at"] < end)]
    ok = ok.sort_values("measured_at")
    steps = ok["depth_m"].diff()
    times = ok["measured_at"]
    recent = steps[times >= t0 - pd.Timedelta(days=quality.THRESHOLDS["recent_days"])].abs()
    inside = steps[times >= baseline + pd.Timedelta(days=1)].dropna()
    typical = recent.quantile(0.99)
    top = inside.abs().sort_values(ascending=False, kind="stable").head(3)
    latest = ok[times >= t0]
    before = ok[times < t0]
    day_of = times.dt.normalize()

    def retained(i):
        # Last ok reading of the step's day against the reading before the step.
        return ok.loc[day_of == day_of[i], "depth_m"].iloc[-1] - ok.loc[i, "depth_m"] + steps[i]

    found = quality.abrupt_steps(series.loc[:t0])
    found = found[found["day"] >= t0 - pd.Timedelta(days=quality.THRESHOLDS["recent_days"])]
    return {
        "p99_abs_reading_step_90d_m": _number(typical),
        "largest_window_reading_steps": [
            {"to": times[i].strftime("%Y-%m-%d %H:%M"), "change_m": _number(inside[i]),
             "hours_since_previous": _number(
                 (times[i] - times.shift()[i]).total_seconds() / 3600, 2),
             "left_at_last_reading_of_that_day_m": _number(retained(i))}
            for i in top.index],
        "window_reading_steps_above_90d_p99": int((inside.abs() > typical).sum()),
        "first_latest_day_reading_minus_previous_m": None if latest.empty or before.empty
        else _number(latest["depth_m"].iloc[0] - before["depth_m"].iloc[-1]),
        "abrupt_daily_steps_90d": [
            {"day": quality.day_text(s.day), "change_m": _number(s.change_m),
             "persists": None if pd.isna(s.persists) else bool(s.persists)}
            for s in found.itertuples()],
    }


def gap_detail(readings: pd.DataFrame, series: pd.Series, baseline, t0) -> dict:
    baseline, t0 = pd.Timestamp(baseline), pd.Timestamp(t0)
    counts = ok_counts(readings)
    days = pd.date_range(baseline, t0, freq="D")
    window = counts.reindex(days, fill_value=0)
    seen = series.loc[:t0]

    def missing(span):
        part = seen.reindex(pd.date_range(t0 - pd.Timedelta(days=span - 1), t0, freq="D"))
        return int(part.isna().sum())

    valid = seen.dropna()
    found = daily.gaps(pd.DataFrame({"station_id": "x", "day": valid.index}))
    last = None if found.empty else found.iloc[-1]
    return {
        "window_days": len(days),
        "window_missing_days": int((window == 0).sum()),
        "window_ok_readings": int(window.sum()),
        "window_days_with_1_ok_reading": [quality.day_text(d) for d in days[window == 1]],
        "window_days_with_2_or_3_ok_readings": [
            quality.day_text(d) for d in days[(window >= 2) & (window <= 3)]],
        "missing_of_last_28_days": missing(28),
        "missing_of_last_90_days": missing(90),
        "longest_gap_days_all_history": 0 if found.empty else int(found["missing_days"].max()),
        "last_gap": None if last is None else {
            "start": quality.day_text(last["gap_start"]),
            "end": quality.day_text(last["gap_end"]),
            "missing_days": int(last["missing_days"])},
    }


def flag_detail(readings: pd.DataFrame, baseline, t0) -> dict:
    baseline, t0 = pd.Timestamp(baseline), pd.Timestamp(t0)
    part = readings[readings["measured_at"] < t0 + pd.Timedelta(days=1)]

    def counts(frame):
        flagged = frame[frame["quality_flag"] != OK]["quality_flag"].value_counts()
        return {"readings": len(frame), "flagged": int(flagged.sum()),
                "by_flag": {k: int(v) for k, v in sorted(flagged.items())}}

    window = part[part["measured_at"] >= baseline]
    return {
        "window": counts(window),
        "last_90_days": counts(part[part["measured_at"] >= t0 - pd.Timedelta(days=89)]),
        "all_history": counts(part),
        "window_flagged_readings": [
            {"measured_at": r.measured_at.strftime("%Y-%m-%d %H:%M"),
             "depth_m": _number(r.depth_m), "quality_flag": r.quality_flag}
            for r in window[window["quality_flag"] != OK].itertuples()],
    }


def after_measurement_day(readings: pd.DataFrame, t0, as_of) -> dict:
    """What the data hold after the issued measurement day, up to ``as_of``."""
    t0 = pd.Timestamp(t0)
    part = readings[(readings["measured_at"] >= t0 + pd.Timedelta(days=1))
                    & (readings["measured_at"] < pd.Timestamp(as_of) + pd.Timedelta(days=1))]
    counts = part["quality_flag"].value_counts()
    return {"readings": len(part), "by_flag": {k: int(v) for k, v in sorted(counts.items())}}


def plateau_detail(readings: pd.DataFrame, series: pd.Series, baseline, t0) -> dict:
    """Repeated values and dense depth bands."""
    baseline, t0 = pd.Timestamp(baseline), pd.Timestamp(t0)
    part = readings[readings["measured_at"] < t0 + pd.Timedelta(days=1)]

    def longest(frame):
        runs = quality.identical_runs(frame)
        if runs.empty:
            return {"days": 0.0, "readings": 0}
        return {"days": _number(runs["days"].max(), 2), "readings": int(runs["readings"].max())}

    seen = series.loc[:t0].dropna()
    levels = pd.DataFrame({"day": seen.index, "median_depth_m": seen.values})
    band = quality.plateau_metrics(levels, t0)
    steps = series.loc[t0 - pd.Timedelta(days=89):t0].diff().dropna()
    latest = float(series[t0])
    low, high = band.get("dense_band_low_m"), band.get("dense_band_high_m")
    return {
        "longest_identical_run_window": longest(part[part["measured_at"] >= baseline]),
        "longest_identical_run_90d": longest(
            part[part["measured_at"] >= t0 - pd.Timedelta(days=89)]),
        "unchanged_adjacent_day_share_90d": _number((steps.abs() < 0.0005).mean(), 4)
        if len(steps) else None,
        "dense_band": band,
        "latest_depth_inside_dense_band": None if low is None else bool(low <= latest <= high),
    }


def reference_values(series: pd.Series, t0, duration: int) -> list[tuple]:
    """The rule's reference sample as ``(end day, change, season year)``."""
    t0 = pd.Timestamp(t0)
    values, _ = watch.reference_changes(series, t0, t0, duration)
    seen = series.loc[:t0]
    boundary = pd.Timestamp(t0.year, 1, 1)
    result, used = [], set()
    for year in range(seen.index.min().year - 1, t0.year + 1):
        centre = watch._anchor(year, t0.month, t0.day)
        for offset in range(-watch.SEASON_HALF_WINDOW, watch.SEASON_HALF_WINDOW + 1):
            end = centre + pd.Timedelta(days=offset)
            first = seen.get(end - pd.Timedelta(days=duration))
            last = seen.get(end)
            if end >= boundary or end in used or first is None or last is None \
                    or pd.isna(first) or pd.isna(last):
                continue
            used.add(end)
            result.append((end, float(last - first), min(year, t0.year - 1)))
    if [v for _, v, _ in result] != values:
        raise ValueError("reference breakdown does not match the rule's reference sample")
    return result


def reference_adequacy(series: pd.Series, t0, duration: int, change: float) -> dict:
    sample = reference_values(series, t0, duration)
    detail = quality.reference_detail(series, t0, duration, change)
    left_out = []
    for season in sorted({s for _, _, s in sample}):
        rest = [(v, s) for _, v, s in sample if s != season]
        trigger = watch.classify(change, [v for v, _ in rest], len({s for _, s in rest}))
        left_out.append({"without_year": int(season), "values": len(rest),
                         "years": trigger.reference_years, "state": trigger.state,
                         "percentile": _number(trigger.percentile, 1)})
    detail["leave_one_year_out_diagnostic"] = left_out
    detail["values_for_one_percentile_point"] = _number(len(sample) / 100, 2)
    return detail


def _result(passed: bool) -> str:
    return MET if passed else NOT_MET


def evaluate_criteria(review: dict) -> list[dict]:
    """Proposed criteria against one review. Local and human items are never met by code."""
    p = PROPOSED
    named = {a["name"]: a for a in review["alternatives"]["results"]}
    filtered = named[f"days_with_at_least_{p['min_ok_readings_endpoint_day']}_ok_readings"]
    earlier = named["ends_one_day_earlier"]
    endpoint = review["endpoint_ok_readings"]
    gaps, flags = review["gaps"], review["flags"]["window"]
    reference = review["reference"]
    left_out = reference["leave_one_year_out_diagnostic"]
    share = review["largest_daily_step_share"]

    def state(item):
        if item["state"] == watch.UNAVAILABLE:
            return NOT_AVAILABLE
        return _result(item["state"] == watch.UNUSUAL)

    if any(x["state"] == watch.NORMAL for x in left_out):
        dq12 = NOT_MET
    elif not left_out or any(x["state"] == watch.UNAVAILABLE for x in left_out):
        dq12 = NOT_AVAILABLE
    else:
        dq12 = MET
    later = review["later_complete_days"]
    if later["days"] == 0:
        dq6 = NOT_AVAILABLE
    else:
        dq6 = _result(later["still_unusual"] >= p["later_complete_days_still_unusual"])
    found = {
        "DQ1": _result(review["reproduced_from_readings"]),
        "DQ2": _result(endpoint["latest_day"] >= p["min_ok_readings_endpoint_day"]),
        "DQ3": _result(endpoint["baseline_day"] >= p["min_ok_readings_endpoint_day"]),
        "DQ4": state(filtered),
        # An alternative that fell back further than one day did not test the question.
        "DQ5": state(earlier) if earlier["end_days_before_issued"] == p["days_ended_earlier"] else NOT_AVAILABLE,
        "DQ6": dq6,
        "DQ7": _result(gaps["window_missing_days"] <= p["max_missing_days_in_window"]),
        "DQ8": _result(flags["flagged"] <= p["max_flagged_share_in_window"] * flags["readings"]),
        "DQ9": NOT_AVAILABLE if share is None else _result(share < p["max_single_step_share"]),
        "DQ10": _result(review["plateau"]["longest_identical_run_90d"]["days"]
                        < p["max_identical_run_days"]),
        "DQ11": _result(reference["years"] >= p["min_reference_years"]
                        and reference["n"] >= p["min_reference_values"]),
        "DQ12": dq12,
        "CO1": _result(review["coordinates"]["coord_status"] == "confirmed"),
        "LE1": NOT_AVAILABLE,
        "LE2": NOT_AVAILABLE,
        "HS1": PENDING_HUMAN,
    }
    return [{"id": identifier, "dimension": dimension, "numeric_proposal": numeric,
             "result": found[identifier]}
            for identifier, dimension, numeric, _ in CRITERIA]


def later_complete_days(readings: pd.DataFrame, series: pd.Series, t0) -> dict:
    """Days after ``t0`` already in the data with a full set of ok readings."""
    t0 = pd.Timestamp(t0)
    counts = ok_counts(readings)
    days = [d for d, n in counts.items()
            if d > t0 and n >= PROPOSED["complete_day_ok_readings"]]
    unusual = sum(watch.observed_trigger(series, d).trigger.state == watch.UNUSUAL for d in days)
    return {"days": len(days), "still_unusual": int(unusual)}


def review_watch(warning: dict, readings: pd.DataFrame, station: dict, as_of) -> dict:
    """Full review of one issued Watch. ``warning`` is read, never changed."""
    t0 = pd.Timestamp(warning["measurement_day"])
    levels = daily.daily_levels(readings, as_of)
    full = feasibility.calendar_series(levels)
    series = full.loc[:t0]
    observed = watch.observed_trigger(series, t0)
    reproduced = bool(
        observed.baseline_day is not None
        and quality.day_text(observed.baseline_day) == warning["baseline_day"]
        and abs(observed.trigger.change_m - warning["observed_change_m"]) <= 0.0015
        and observed.trigger.reference_n == warning["observed_reference_n"]
        and observed.trigger.state == watch.UNUSUAL)
    if not reproduced:
        raise ValueError(f"{warning['station_id']}: the issued Watch does not reproduce")
    baseline, change = observed.baseline_day, observed.trigger.change_m
    counts = ok_counts(readings)
    window = quality.window_detail(readings, series, baseline, t0)
    step = window["largest_daily_step"]
    used = readings[(readings["measured_at"] >= baseline)
                    & (readings["measured_at"] < t0 + pd.Timedelta(days=1))]
    evidence = {
        "station_id": warning["station_id"], "measurement_day": warning["measurement_day"],
        "baseline_day": warning["baseline_day"],
        "baseline_depth_m": warning["baseline_depth_m"],
        "latest_depth_m": warning["latest_depth_m"],
        "reference": [[quality.day_text(e), round(v, 6)]
                      for e, v, _ in reference_values(series, t0, observed.duration_days)],
        "window_readings": [[r.measured_at.isoformat(), round(float(r.depth_m), 6),
                             r.quality_flag] for r in used.itertuples()],
    }
    review = {
        "station_id": warning["station_id"], "name": station.get("display_name"),
        "district": station.get("district"),
        "issued": {k: warning.get(k) for k in (
            "measurement_day", "measured_at", "baseline_day", "observed_change_m",
            "observed_percentile", "observed_reference_n", "observed_reference_years",
            "severity_band", "severity_capped", "evidence_band", "missing_days_28")},
        "evidence_fingerprint": canonical_sha256(evidence),
        "reproduced_from_readings": reproduced,
        "endpoint_ok_readings": {"baseline_day": int(counts.get(baseline, 0)),
                                 "latest_day": int(counts.get(t0, 0))},
        "latest_day_clock_times": [
            t.strftime("%H:%M") for t in used[used["measured_at"] >= t0]["measured_at"]],
        "alternatives": alternatives(readings[readings["measured_at"]
                                              < t0 + pd.Timedelta(days=1)], series, t0),
        "same_clock_changes_diagnostic": same_clock_changes(readings, baseline, t0),
        "largest_daily_step": step,
        "largest_daily_step_share": None if step is None else step["share_of_change"],
        "daily_window": window["days"],
        "abrupt": abrupt_detail(readings, series, baseline, t0),
        "gaps": gap_detail(readings, series, baseline, t0),
        "flags": flag_detail(readings, baseline, t0),
        "plateau": plateau_detail(readings, series, baseline, t0),
        "reference": reference_adequacy(series, t0, observed.duration_days, change),
        "later_complete_days": later_complete_days(readings, full, t0),
        "after_measurement_day": after_measurement_day(readings, t0, as_of),
        "coordinates": {"coord_status": station.get("coord_status"),
                        "coord_note": station.get("coord_note")},
    }
    review["criteria"] = evaluate_criteria(review)
    return review


def status_entry(review: dict, warning: dict) -> dict:
    """Machine-readable status. Always ``needs_verification``: only a person may change that."""
    results = {c["id"]: c["result"] for c in review["criteria"]}
    quality_ids = [c[0] for c in CRITERIA if c[1] == "data_quality"]
    coordinate = review["coordinates"]["coord_status"]
    return {
        "station_id": review["station_id"],
        "measurement_day": review["issued"]["measurement_day"],
        "verification_state": NEEDS_VERIFICATION,
        "notification_eligible": False,
        "dimensions": {
            "rule_based_observed_watch": "issued_and_reproduced",
            "station_data_quality": "not_verified",
            "coordinates": "confirmed" if coordinate == "confirmed"
            else f"{coordinate}_not_confirmed",
            "local_conditions": "not_confirmed",
            "human_signoff": "none",
        },
        "criteria": results,
        "proposed_quality_criteria_not_met": [i for i in quality_ids if results[i] == NOT_MET],
        "proposed_quality_criteria_not_available": [
            i for i in quality_ids if results[i] == NOT_AVAILABLE],
        "evidence_fingerprint": review["evidence_fingerprint"],
        "issued_record_sha256": canonical_sha256(warning),
        "signoff": None,
    }


def coordinate_rows(path: Path | None) -> dict:
    if path is None or not path.is_file():
        return {}
    with open(path, encoding="utf-8", newline="") as handle:
        return {row["station_id"]: row for row in csv.DictReader(handle)}


def run(publication: Path, output: Path, coordinates: Path | None = None) -> dict:
    checksums = verify_publication(publication)
    tables = publication / "tables"
    load = lambda name: json.loads((tables / name).read_text(encoding="utf-8"))  # noqa: E731
    manifest = json.loads((publication / "manifest.json").read_text(encoding="utf-8"))
    as_of = pd.Timestamp(manifest["as_of"])
    stations = {s["id"]: s for s in load("stations.json")}
    warnings = sorted((w for w in load("issued_warnings.json") if w["status"] == watch.WATCH),
                      key=lambda w: w["station_id"])
    ids = [w["station_id"] for w in warnings]
    readings = read_station_readings(tables / "readings.csv", ids)
    published = pd.read_csv(tables / "daily_levels.csv", parse_dates=["day"])
    known = coordinate_rows(coordinates)
    reviews, entries = [], {}
    for warning in warnings:
        identifier = warning["station_id"]
        own = readings[readings["station_id"] == identifier]
        mine = daily.daily_levels(own, as_of).set_index("day")["median_depth_m"]
        theirs = published[published["station_id"] == identifier].set_index("day")[
            "median_depth_m"]
        if not (mine.index.equals(theirs.index) and ((mine - theirs).abs() <= 0.0015).all()):
            raise ValueError(f"{identifier}: daily levels differ from the publication")
        review = review_watch(warning, own, stations[identifier], as_of)
        if identifier in known:
            row = known[identifier]
            review["coordinates"].update(
                {k: row.get(k) for k in ("source_identifier", "evidence_independence",
                                         "proposed_status", "note")})
        reviews.append(review)
        entries[f"{identifier}|{warning['measurement_day']}"] = status_entry(review, warning)
    inputs = {"publication": publication.name, "publication_id": manifest["publication_id"],
              "as_of": manifest["as_of"], "publication_sha256": checksums,
              "coordinate_table_sha256": sha256(coordinates)
              if coordinates and coordinates.is_file() else None}
    criteria = [{"id": i, "dimension": d, "numeric_proposal": n, "text": t.format(**PROPOSED)}
                for i, d, n, t in CRITERIA]
    status = {
        "format": "watch-verification-status-draft-1", "review_version": REVIEW_VERSION,
        "criteria_version": CRITERIA_VERSION,
        "note": "Every Watch needs verification (D-09). Criteria are proposals; meeting them "
                "does not verify a Watch. The publication and the Watch rule are unchanged.",
        "inputs": inputs, "proposed_values": PROPOSED, "criteria": criteria,
        "watches": entries,
    }
    diagnostics = {"review_version": REVIEW_VERSION, "note": DIAGNOSTIC
                   + "; descriptive only, no forecast or model error", "inputs": inputs,
                   "watches": reviews}
    # The inputs must be untouched by this run.
    if verify_publication(publication) != checksums:
        raise ValueError("the publication changed during the review")
    output.mkdir(parents=True, exist_ok=True)
    _write_text(output / "watch_diagnostics.json", _json_text(diagnostics))
    _write_text(output / "verification_status.json", _json_text(status))
    return {"status": status, "reviews": reviews}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--publication", type=Path, help="publication folder (default: current)")
    args = parser.parse_args(argv)
    publication = args.publication or current_publication(config.ARTIFACTS_ROOT / "publications")
    result = run(publication, config.ARTIFACTS_ROOT / "watch_review",
                 coordinates=config.ARTIFACTS_ROOT / "coordinates" / "verification.csv")
    for review in result["reviews"]:
        entry = result["status"]["watches"][
            f"{review['station_id']}|{review['issued']['measurement_day']}"]
        brief = {
            "station": f"{review['station_id']} {review['name']}",
            "t0": review["issued"]["measurement_day"],
            "change": review["issued"]["observed_change_m"],
            "band": review["issued"]["severity_band"],
            "endpoints": review["endpoint_ok_readings"],
            "clock": review["latest_day_clock_times"],
            "alt": [[a["name"], a["end_day"], a.get("change_m"), a["state"],
                     a.get("percentile"), a.get("severity_band"), a.get("reason")]
                    for a in review["alternatives"]["results"][1:]],
            "same_clock": review["same_clock_changes_diagnostic"],
            "step_share": review["largest_daily_step_share"],
            "abrupt": {k: v for k, v in review["abrupt"].items()},
            "gaps": {k: v for k, v in review["gaps"].items()},
            "flags": {k: v for k, v in review["flags"].items()
                      if k != "window_flagged_readings"},
            "flag_depths": sorted({r["depth_m"] for r in
                                   review["flags"]["window_flagged_readings"]})[:12],
            "plateau": [review["plateau"]["longest_identical_run_window"],
                        review["plateau"]["longest_identical_run_90d"],
                        review["plateau"]["unchanged_adjacent_day_share_90d"],
                        review["plateau"]["dense_band"],
                        review["plateau"]["latest_depth_inside_dense_band"]],
            "ref": {k: review["reference"][k] for k in (
                "n", "years", "non_overlapping_windows", "excess_over_max_m",
                "values_at_or_above_change", "leave_one_year_out_diagnostic")},
            "coord": review["coordinates"]["coord_status"],
            "not_met": entry["proposed_quality_criteria_not_met"],
            "na": entry["proposed_quality_criteria_not_available"],
        }
        sys.stdout.write(json.dumps(brief, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
