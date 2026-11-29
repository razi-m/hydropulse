"""Build the measured-only publication payload (Schema section 3). Pure functions.

No forecast is produced: every outlook is unavailable, and each warning rests on
measured evidence only. Warning and evidence rules come from ``hydropulse_ml``
(TRD sections 5.3 and 5.4). Rows refer to each other by natural keys (station id,
snapshot resource and MD5, model version id, publication fingerprint), so a
loader can assign database identifiers.
"""

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from . import _ml  # noqa: F401
from hydropulse_ml import evidence, feasibility, watch
from hydropulse_ml.features import history
from hydropulse_ml.validation import OK

IST = timezone(timedelta(hours=5, minutes=30))
SCHEMA_VERSION = "publication-draft-1"
STATION_COLUMNS = (
    "id", "source_key", "source_name", "display_name", "district", "district_lgd_code",
    "source_latitude", "source_longitude", "display_latitude", "display_longitude",
    "coord_status", "coord_source", "coord_note", "is_pilot", "quality_note",
    "first_measured_at", "last_measured_at")


def timestamp(value) -> str | None:
    """A source time, read as IST (assumption A1), with its offset."""
    if value is None or pd.isna(value):
        return None
    return pd.Timestamp(value).strftime("%Y-%m-%dT%H:%M:%S+05:30")


def day(value) -> str | None:
    return None if value is None or pd.isna(value) else str(pd.Timestamp(value).date())


def number(value, places: int = 3):
    # The same rounding as the daily-level table, so a day never shows two values.
    return None if value is None or pd.isna(value) else float(np.round(float(value), places))


def season_depth_percentile(series: pd.Series, t0) -> float | None:
    """D(t0) among prior-year daily medians within 15 days of its day of year.

    A window that wraps over New Year counts with the earlier year, as in the
    Watch reference (``watch.reference_changes``).
    """
    t0 = pd.Timestamp(t0)
    seen = history(series, t0)
    if seen.empty or pd.isna(seen.get(t0)):
        return None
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
    if len(years) < watch.MIN_REFERENCE_YEARS:
        return None
    return round(watch.midrank_percentile(float(seen[t0]), values), 1)


def station_issue(series: pd.Series | None, last_time, issued: datetime, forecast_reason: str,
                  model_version_id: str | None) -> tuple[dict, dict]:
    """``(outlook, warning)`` for one station at the issue time."""
    issue_day = pd.Timestamp(issued.astimezone(IST).date())
    outlook = {
        "issued_at": issued.isoformat(timespec="seconds"), "measured_at": None,
        "measurement_day": None, "latest_depth_m": None, "target_day": None,
        "available": False, "unavailable_reason": forecast_reason,
        "predicted_change_m": None, "predicted_depth_m": None,
        "interval_lo_m": None, "interval_hi_m": None, "model_version_id": model_version_id,
    }
    warning = {
        "issued_at": outlook["issued_at"], "measured_at": None, "measurement_day": None,
        "latest_depth_m": None, "baseline_day": None, "baseline_depth_m": None,
        "observed_duration_days": None, "observed_window_valid_days": None,
        "observed_change_m": None, "observed_percentile": None,
        "observed_reference_n": None, "observed_reference_years": None,
        "observed_state": watch.UNAVAILABLE,
        "forecast_change_m": None, "forecast_percentile": None,
        "forecast_reference_n": None, "forecast_reference_years": None,
        "forecast_state": watch.UNAVAILABLE,
        "status": watch.INSUFFICIENT, "trigger": None, "severity_band": None,
        "observed_evidence": None, "forecast_evidence": None, "evidence_band": None,
        "severity_capped": False, "missing_days_28": None, "season_depth_percentile": None,
        "l0_stress": None, "catalog_version": None, "evidence_reason": "No valid readings yet",
        "status_reason": "No valid readings yet",
        "action_text": evidence.action_text(watch.INSUFFICIENT, None), "is_new_watch": False,
    }
    if series is None or series.empty:
        return outlook, warning
    t0 = series.last_valid_index()
    latest = number(series[t0])
    shared = {"measured_at": timestamp(last_time), "measurement_day": day(t0),
              "latest_depth_m": latest}
    outlook.update(shared, target_day=day(t0 + pd.Timedelta(days=watch.HORIZON_DAYS)))
    stale = watch.is_stale(t0, issue_day)
    observed = watch.observed_trigger(series, t0)
    trigger = observed.trigger
    available = trigger.state != watch.UNAVAILABLE
    decision = watch.decide(trigger.state, watch.UNAVAILABLE, stale, t0)
    watching = decision["status"] == watch.WATCH
    age = (issue_day - t0).days
    complete, missing = evidence.completeness(series, t0)
    score = (evidence.observed_evidence(evidence.freshness(age), complete)
             if available else None)
    headline = evidence.headline(trigger.severity_band if watching else None, score, None, None)
    band = None if headline is None else evidence.band(headline)
    reason = f"Observed: {trigger.state}" + (f" ({trigger.reason})" if trigger.reason else "")
    if stale:
        reason = f"No new readings since {day(t0)}; " + reason
    warning.update(
        shared, baseline_day=day(observed.baseline_day),
        baseline_depth_m=number(observed.baseline_depth_m),
        observed_duration_days=observed.duration_days,
        observed_window_valid_days=observed.window_valid_days,
        observed_change_m=number(trigger.change_m) if available else None,
        observed_percentile=number(trigger.percentile, 1) if available else None,
        observed_reference_n=trigger.reference_n if available else None,
        observed_reference_years=trigger.reference_years if available else None,
        observed_state=trigger.state, status=decision["status"], trigger=decision["trigger"],
        severity_band=trigger.severity_band if watching else None,
        severity_capped=trigger.severity_capped if watching else False,
        observed_evidence=score, evidence_band=band, missing_days_28=missing,
        season_depth_percentile=season_depth_percentile(series, t0),
        evidence_reason=(f"Input {age} days old at issue; "
                         f"{missing} of the 28 days to {day(t0)} had no valid reading"),
        status_reason=f"{reason}; Forecast: unavailable ({forecast_reason})",
        action_text=evidence.action_text(decision["status"], band))
    return outlook, warning


def is_new_watch(warning: dict, previous: dict | None) -> bool:
    if warning["status"] != watch.WATCH:
        return False
    if previous is None or previous["status"] != watch.WATCH:
        return True
    return previous["severity_band"] < warning["severity_band"]


def build(ingested, evaluation: dict | None, extra_snapshots: list, issued: datetime,
          fingerprint: str, run_id: int, previous_warnings: dict, no_model_reason: str) -> dict:
    """All publication tables, keyed by table name."""
    pilot = [s for s in ingested.stations if s["is_pilot"]]
    pilot_ids = {s["id"] for s in pilot}
    published = issued.isoformat(timespec="seconds")

    snapshots, links, run_links = [], [], []
    for item in ingested.snapshots:
        source = item["source"]
        snapshots.append({
            "resource_id": source.resource_id, "md5": source.md5,
            "source_url": source.source_url, "size_bytes": source.size_bytes,
            "source_last_modified": source.source_last_modified,
            "fetched_at": source.fetched_at, "local_path": str(source.path),
            "latest_measured_at": timestamp(item["latest_measured_at"]),
            "validation_status": "valid", "validated_at": published,
            "validation_note": None, "retained": True})
        links.append(source.key())
        run_links.append({**source.key(), "role": "reused"})
    known = {(s["resource_id"], s["md5"]) for s in snapshots}
    for item in extra_snapshots:  # training inputs of an older model that aren't inputs now
        if (item["resource_id"], item["md5"]) not in known:
            snapshots.append(item)

    ok = ingested.readings[ingested.readings["quality_flag"] == OK]
    span = ok.groupby("station_id")["measured_at"].agg(["min", "max"])
    stations = []
    for station in ingested.stations:
        row = dict(station)
        found = station["id"] in span.index
        row["first_measured_at"] = timestamp(span.at[station["id"], "min"]) if found else None
        row["last_measured_at"] = timestamp(span.at[station["id"], "max"]) if found else None
        stations.append({k: row[k] for k in STATION_COLUMNS})

    levels = ingested.daily[ingested.daily["station_id"].isin(pilot_ids)]
    series = {identifier: feasibility.calendar_series(group)
              for identifier, group in levels.groupby("station_id")}

    outlooks, warnings = [], []
    for station in pilot:
        identifier = station["id"]
        reason, model_id = no_model_reason, None
        if evaluation and evaluation["station_id"] == identifier:
            reason = evaluation["evaluation"]["outcome_reason"]
            model_id = evaluation["model_version"]["id"]
        last = span.at[identifier, "max"] if identifier in span.index else None
        outlook, warning = station_issue(series.get(identifier), last, issued, reason, model_id)
        warning["is_new_watch"] = is_new_watch(warning, previous_warnings.get(identifier))
        outlooks.append({"station_id": identifier, **outlook})
        warnings.append({"station_id": identifier, **warning})

    evaluations, versions, version_links, publication_models = [], [], [], []
    if evaluation and evaluation["station_id"] in pilot_ids:
        evaluations.append(evaluation["evaluation"])
        version = evaluation["model_version"]
        versions.append({**version, "created_at": published})
        publication_models.append({"model_version_id": version["id"]})
        for md5 in evaluation["source_md5s"]:
            match = [s for s in snapshots if s["md5"] == md5]
            if not match:
                raise ValueError(f"model training snapshot {md5} is unknown")
            version_links.append({"model_version_id": version["id"],
                                  "resource_id": match[0]["resource_id"], "md5": md5})

    readings = ingested.readings[ingested.readings["station_id"].isin(pilot_ids)]
    by_file = {i["source"].path.name: i["source"] for i in ingested.snapshots}
    readings = pd.DataFrame({
        "station_id": readings["station_id"],
        "measured_at": readings["measured_at"].dt.strftime("%Y-%m-%dT%H:%M:%S+05:30"),
        "depth_m": readings["depth_m"].round(3), "quality_flag": readings["quality_flag"],
        "resource_id": readings["source_file"].map(lambda f: by_file[f].resource_id),
        "md5": readings["source_file"].map(lambda f: by_file[f].md5)})
    daily_levels = pd.DataFrame({
        "station_id": levels["station_id"], "day": levels["day"].dt.strftime("%Y-%m-%d"),
        "median_depth_m": levels["median_depth_m"].round(3),
        "n_readings": levels["n_readings"], "n_flagged": levels["n_flagged"]})

    return {
        "stations": stations,
        "station_aliases": [{"source_key": s["source_key"], "station_id": s["id"],
                             "reason": "initial"} for s in ingested.stations],
        "areas": [{"id": "ar_" + s["id"][3:], "name": s["display_name"], "station_id": s["id"],
                   "boundary_geojson": None, "boundary_source": None} for s in pilot],
        "source_snapshots": snapshots, "run_snapshots": run_links,
        "publication_snapshots": links,
        "publications": [{
            "processing_fingerprint": fingerprint, "run_id": run_id, "published_at": published,
            "kind": "normal", "is_current": True, "note": None}],
        "model_versions": versions, "model_version_snapshots": version_links,
        "publication_models": publication_models,
        "station_model_evaluations": evaluations,
        "issued_outlooks": outlooks, "issued_warnings": warnings,
        "readings": readings, "daily_levels": daily_levels,
    }
