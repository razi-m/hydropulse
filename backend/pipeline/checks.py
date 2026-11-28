"""Check a payload against the constraints of Schema section 3 before it is committed."""

import math
import re

from . import _ml  # noqa: F401
from hydropulse_ml import evidence, watch
from hydropulse_ml.validation import QUALITY_FLAGS

STATION_ID = re.compile(r"^st_[0-9a-f]{12}$")
MD5 = re.compile(r"^[0-9a-f]{32}$")
COORD = ("unverified", "plausible", "conflict", "confirmed")
STATES = (watch.UNUSUAL, watch.NORMAL, watch.UNAVAILABLE)


class PayloadError(ValueError):
    """The payload breaks a schema constraint."""


def _unique(rows, *keys) -> bool:
    seen = [tuple(r[k] for k in keys) for r in rows]
    return len(seen) == len(set(seen))


def check(tables: dict) -> dict:
    """Raise ``PayloadError`` listing every broken rule; return row counts."""
    problems: list = []

    def need(condition, message):
        if not condition and len(problems) < 50:
            problems.append(message)

    stations = {s["id"]: s for s in tables["stations"]}
    need(len(stations) == len(tables["stations"]), "station ids are not unique")
    for s in stations.values():
        need(STATION_ID.match(s["id"]), f"bad station id {s['id']}")
        need(s["coord_status"] in COORD, f"{s['id']}: coord_status")
        need((s["display_latitude"], s["display_longitude"])
             == (s["source_latitude"], s["source_longitude"]) or s["coord_source"],
             f"{s['id']}: corrected coordinates need a source")
    snapshots = {(s["resource_id"], s["md5"]) for s in tables["source_snapshots"]}
    need(len(snapshots) == len(tables["source_snapshots"]), "snapshots are not unique")
    need(all(MD5.match(m) for _, m in snapshots), "bad snapshot md5")
    for name in ("run_snapshots", "publication_snapshots", "model_version_snapshots"):
        need(all((r["resource_id"], r["md5"]) in snapshots for r in tables[name]),
             f"{name}: unknown snapshot")
    need(len(tables["publications"]) == 1 and tables["publications"][0]["is_current"],
         "a payload holds exactly one current publication")
    versions = {v["id"] for v in tables["model_versions"]}
    linked = {r["model_version_id"] for r in tables["publication_models"]}
    need(linked <= versions, "publication_models: unknown model version")

    for row in tables["station_model_evaluations"]:
        need(row["station_id"] in stations, "evaluation: unknown station")
        need(row["outcome"] in ("passed", "failed", "training_unavailable"), "outcome value")
        need((row["model_version_id"] is None) == (row["outcome"] == "training_unavailable"),
             "model_version_id is null iff training was unavailable")
        need(bool(row["outcome_reason"]), "outcome_reason is required")
        if row["outcome"] != "passed":
            need(row["error_quantiles"] is None and row["interval_lo_m"] is None,
                 "no quantiles or interval without a passed gate")

    outlooks = tables["issued_outlooks"]
    need(_unique(outlooks, "station_id"), "one outlook per station")
    for o in outlooks:
        need(o["station_id"] in stations, "outlook: unknown station")
        need(o["available"] or o["unavailable_reason"], "unavailable outlook needs a reason")
        if not o["available"]:
            need(all(o[k] is None for k in ("predicted_change_m", "predicted_depth_m",
                                            "interval_lo_m", "interval_hi_m")),
                 f"{o['station_id']}: unavailable outlook holds values")
        need(o["model_version_id"] is None or o["model_version_id"] in linked,
             "outlook model version is not linked to the publication")

    warnings = tables["issued_warnings"]
    need(_unique(warnings, "station_id"), "one warning per station")
    need({w["station_id"] for w in warnings} == {a["station_id"] for a in tables["areas"]},
         "every area needs a warning")
    for w in warnings:
        who = w["station_id"]
        need(w["observed_state"] in STATES and w["forecast_state"] in STATES, f"{who}: state")
        watching = w["status"] == watch.WATCH
        need(w["status"] in (watch.WATCH, watch.NO_UNUSUAL, watch.INSUFFICIENT),
             f"{who}: status")
        need((w["trigger"] is not None) == watching, f"{who}: trigger iff watch")
        need((w["severity_band"] is not None) == watching, f"{who}: severity iff watch")
        allowed = watch.decide(w["observed_state"], w["forecast_state"])["status"]
        need(w["status"] in (allowed, watch.INSUFFICIENT), f"{who}: decision table")
        for key in ("observed", "forecast"):
            if w[f"{key}_state"] == watch.UNAVAILABLE:
                need(w[f"{key}_evidence"] is None and w[f"{key}_change_m"] is None,
                     f"{who}: unavailable {key} trigger holds values")
        scores = [w["observed_evidence"], w["forecast_evidence"]]
        need(all(s is None or (isinstance(s, int) and 0 <= s <= 100) for s in scores),
             f"{who}: evidence range")
        if w["evidence_band"] is not None:
            need(any(s is not None and evidence.band(s) == w["evidence_band"] for s in scores),
                 f"{who}: evidence band doesn't match a score")

    readings, daily = tables["readings"], tables["daily_levels"]
    need(not readings.duplicated(["station_id", "measured_at"]).any(), "readings key")
    need(not daily.duplicated(["station_id", "day"]).any(), "daily key")
    need(set(readings["quality_flag"]) <= set(QUALITY_FLAGS), "quality flag value")
    need(set(zip(readings["resource_id"], readings["md5"])) <= snapshots, "reading snapshot")
    need((daily["n_readings"] >= 1).all(), "daily n_readings")
    need(set(readings["station_id"]) | set(daily["station_id"]) <= set(stations),
         "reading station")
    need(readings["depth_m"].map(math.isfinite).all(), "reading depth")
    if problems:
        raise PayloadError("; ".join(problems))
    return {name: len(rows) for name, rows in tables.items()}
