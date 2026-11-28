"""Read-time rules of TRD section 5.3.5 and the ranking of section 5.4.

These are computed when data is read, not when it is published. The database view
(CT-02) is owned by the database side; this is the reference behaviour for the
local read model and for shared test vectors.
"""

from datetime import date, datetime

from . import _ml  # noqa: F401
from hydropulse_ml import evidence, watch
from .payload import IST


def _day(text: str | None) -> date | None:
    return None if text is None else datetime.fromisoformat(text).astimezone(IST).date()


def effective(warning: dict, outlook: dict, last_measured_at: str | None, now: datetime,
              rolled_back: bool = False) -> dict:
    today = now.astimezone(IST).date()
    live, used = _day(last_measured_at), _day(warning["measured_at"])
    limit = watch.STALE_AFTER_DAYS
    station_stale = live is None or (today - live).days > limit
    input_stale = used is None or (today - used).days > limit
    status = watch.INSUFFICIENT if station_stale or input_stale else warning["status"]
    reason = None
    if live is None:
        reason = "No valid readings yet"
    elif station_stale:
        reason = f"No new readings since {live}"
    elif input_stale:
        reason = (f"Latest warning was based on readings from {used}; "
                  "awaiting a new publication")
    target = outlook.get("target_day")
    active = bool(outlook["available"] and target and today <= date.fromisoformat(target)
                  and not input_stale)
    newer = bool(last_measured_at and warning["measured_at"]
                 and datetime.fromisoformat(last_measured_at)
                 > datetime.fromisoformat(warning["measured_at"]))
    return {"effective_status": status, "effective_reason": reason,
            "station_stale": station_stale, "input_stale": input_stale,
            "outlook_active": active,
            "outlook_expired": bool(outlook["available"] and not active),
            "has_newer_readings": newer, "is_rolled_back": rolled_back,
            "days_since_measurement": None if live is None else (today - live).days}


def current_status(store, now: datetime) -> list[dict]:
    """One row per pilot area of the current publication, in the TRD 5.4 order."""
    entry = store.current()
    if entry is None:
        return []
    newest = max(e["publication_id"] for e in store.index()["publications"])
    stations = {s["id"]: s for s in store.read(entry, "stations")}
    outlooks = {o["station_id"]: o for o in store.read(entry, "issued_outlooks")}
    # Measurements are not versioned: the live latest time comes from the newest publication.
    latest_entry = store.entry(newest)
    live = {s["id"]: s["last_measured_at"] for s in store.read(latest_entry, "stations")}
    rows = []
    for warning in store.read(entry, "issued_warnings"):
        station = stations[warning["station_id"]]
        outlook = outlooks[warning["station_id"]]
        read = effective(warning, outlook, live.get(station["id"]), now,
                         entry["publication_id"] != newest)
        mappable = station["coord_status"] in ("plausible", "confirmed")
        rows.append({
            "station_id": station["id"], "display_name": station["display_name"],
            "district": station["district"], "coord_status": station["coord_status"],
            "display_latitude": station["display_latitude"] if mappable else None,
            "display_longitude": station["display_longitude"] if mappable else None,
            "last_measured_at": live.get(station["id"]), "warning": warning,
            "outlook": outlook, **read})

    def order(row):
        w = row["warning"]
        return evidence.ranking_key({
            "status": row["effective_status"],
            "severity_band": w["severity_band"] if row["effective_status"] == "watch" else None,
            "headline_evidence": w["observed_evidence"], "other_evidence": w["forecast_evidence"],
            "display_name": row["display_name"], "station_id": row["station_id"]})

    return sorted(rows, key=order)
