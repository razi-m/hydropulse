"""CT-06: Borewell check L1 reference evaluator (TRD section 5.7). PRODUCER PROPOSAL.

Pure and deterministic: standard library only, no clock, files or network. The
caller passes ``today`` (an IST calendar date). Contract: docs/BorewellContract.md.
Shared vectors: backend/config/borewell_vectors.proposal-1.json.

All depths are metres below ground; larger is deeper. A station level describes
groundwater near the station. It is never a measurement inside a private well.

No failure probability is computed: no forecast has been released and no error
quantiles are published. Values the documents mark "(proposal)" are applied only
when named in ``unapproved``; by default none is.
"""

import math
import re
from datetime import date

CONTRACT = "ct06-proposal-1"

MATCH_DAYS = 3                  # TRD 5.7.4
STALE_AFTER_DAYS = 7            # TRD 5.3.5
HORIZON_DAYS = 14               # TRD 5.7.1
MAX_DISTANCE_KM = 3.0           # TRD 5.7.4 (UserFlows calls the search radius a proposal)
EARTH_RADIUS_KM = 6371.0        # same as ml audit.distance_km
MIN_RATE_M_PER_14_DAYS = 0.10   # TRD 5.7.4
WHAT_IF_CAP_DAYS = 60           # TRD 5.7.4, FR22
METRES_PER_FOOT = 0.3048
ELIGIBLE_COORDS = ("plausible", "confirmed")
COORD_STATUSES = ("plausible", "confirmed", "conflict", "unverified")

# Marked "(proposal)" in the TRD. Off unless explicitly requested.
SUBMERGENCE_FLAG = "pump_submergence"
RISK_BAND_FLAG = "risk_bands"
UNAPPROVED_FLAGS = (SUBMERGENCE_FLAG, RISK_BAND_FLAG)
PROPOSED_SUBMERGENCE_M = 3.0

WELL_ESTIMATE, CONTEXT_ONLY = "well_estimate", "station_context_only"
UNAVAILABLE, INVALID = "unavailable", "invalid_input"

CAVEATS = {
    "hard_rock": "Wells in hard rock depend on fractures; your well can behave differently "
                 "from the station.",
    "station_not_your_well": "Station readings describe groundwater near the station, "
                             "not the level inside your borewell.",
    "mechanical_faults": "Mechanical faults aren't covered.",
    "general_guidance": "General guidance, not an engineering survey.",
    "context_only": "Station-level context only.",
    "drawdown_unknown": "Pumping drawdown unknown: real risk is higher.",
    "fractures_unknown": "Water-struck depths not entered: your well can weaken well before "
                         "the water reaches the pump.",
    "position_unverified": "Station position is as reported by the source, not verified. "
                           "The distance is approximate.",
    "station_stale": "The station has no reading in the last 7 days.",
}

DEPTH_FIELDS = ("pumpDepth", "drilledDepth", "restingLevel", "pumpingLevel")
POSITIVE_FIELDS = DEPTH_FIELDS + ("dailyNeed", "pumpingHours", "sumpSize")
_DECIMAL = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def round3(value: float) -> float:
    """Three decimals, halves away from zero; never negative zero."""
    magnitude = math.floor(abs(value) * 1000 + 0.5 + 1e-7) / 1000
    return -magnitude if value < 0 and magnitude else magnitude


def parse_day(text) -> date | None:
    if not isinstance(text, str) or not _DATE.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _decimal(text: str) -> float:
    """A plain non-negative decimal, else NaN (no sign, exponent or separators)."""
    text = text.strip()
    if not _DECIMAL.fullmatch(text):
        return math.nan
    value = float(text)
    return value if math.isfinite(value) else math.nan


def validate_draft(draft: dict, today: str) -> dict:
    """``{field: error code}`` for the browser form. A later rule replaces an earlier one."""
    now = parse_day(today)
    if now is None:
        raise ValueError(f"today must be YYYY-MM-DD: {today!r}")
    text = lambda key: (draft.get(key) or "").strip()  # noqa: E731
    errors = {}
    if draft.get("depthUnit", "m") not in ("m", "ft"):
        errors["depthUnit"] = "unknown_unit"
    for key in POSITIVE_FIELDS:
        if not text(key):
            continue
        value = _decimal(text(key))
        zero_allowed = key in ("restingLevel", "pumpingLevel")
        if math.isnan(value) or (value == 0 and not zero_allowed):
            errors[key] = "not_nonnegative_decimal" if zero_allowed else "not_positive_decimal"

    number = lambda key: _decimal(text(key))  # noqa: E731
    pump, drilled = number("pumpDepth"), number("drilledDepth")
    resting, pumping = number("restingLevel"), number("pumpingLevel")
    # Comparisons with NaN are false, so an absent or malformed value triggers nothing.
    if not text("pumpDepth"):
        errors["pumpDepth"] = "required"
    if pump >= drilled:
        errors["pumpDepth"] = "not_shallower_than_drilled"
    if resting > drilled:
        errors["restingLevel"] = "deeper_than_drilled"
    if pumping > drilled:
        errors["pumpingLevel"] = "deeper_than_drilled"
    if pumping > pump:
        errors["pumpingLevel"] = "deeper_than_pump"
    if pumping < resting:
        errors["pumpingLevel"] = "shallower_than_resting"
    if number("pumpingHours") > 24:
        errors["pumpingHours"] = "above_24"

    if text("waterStruckDepths"):
        depths = [_decimal(v) for v in re.split(r"[,\n]", draft["waterStruckDepths"])]
        if any(math.isnan(v) or v <= 0 for v in depths):
            errors["waterStruckDepths"] = "not_positive_list"
        elif any(v > drilled for v in depths):
            errors["waterStruckDepths"] = "deeper_than_drilled"

    day_text = draft.get("restingDate") or ""
    if day_text and (parse_day(day_text) is None or parse_day(day_text) > now):
        errors["restingDate"] = "invalid_date"
    if text("restingLevel") and not day_text:
        errors["restingDate"] = "required_with_level"
    if day_text and not text("restingLevel"):
        errors["restingLevel"] = "required_with_date"

    if text("pastEpisodes"):
        days = [v.strip() for v in draft["pastEpisodes"].split(",")]
        if any(parse_day(v) is None or parse_day(v) > now for v in days):
            errors["pastEpisodes"] = "invalid_date"
        elif len(set(days)) != len(days):
            errors["pastEpisodes"] = "duplicate_date"
    return errors


def normalize_inputs(draft: dict) -> dict:
    """Validated draft strings as metres. Call only when ``validate_draft`` is empty."""
    factor = METRES_PER_FOOT if draft.get("depthUnit", "m") == "ft" else 1.0

    def depth(key):
        text = (draft.get(key) or "").strip()
        return round3(_decimal(text) * factor) if text else None

    listed = (draft.get("waterStruckDepths") or "").strip()
    struck = sorted({round3(_decimal(v) * factor) for v in re.split(r"[,\n]", listed)}) \
        if listed else []
    return {"pump_depth_m": depth("pumpDepth"), "drilled_depth_m": depth("drilledDepth"),
            "water_struck_depths_m": struck, "resting_level_m": depth("restingLevel"),
            "resting_day": draft.get("restingDate") or None,
            "pumping_level_m": depth("pumpingLevel")}


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine distance, rounded to 3 decimals; all comparisons use this value."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return round3(EARTH_RADIUS_KM * 2 * math.asin(math.sqrt(a)))


def station_distance(station: dict, well_location: dict | None) -> float | None:
    """``None`` unless both positions exist and the station's may be used."""
    status = station.get("coord_status")
    if status not in COORD_STATUSES:
        raise ValueError(f"unknown coord_status: {status!r}")
    lat, lon = station.get("display_latitude"), station.get("display_longitude")
    if well_location is None or status not in ELIGIBLE_COORDS or lat is None or lon is None:
        return None
    here = (well_location["latitude"], well_location["longitude"])
    for latitude, longitude in (here, (lat, lon)):
        if not (math.isfinite(latitude) and math.isfinite(longitude)
                and -90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError(f"coordinates out of range: {latitude}, {longitude}")
    return distance_km(here[0], here[1], lat, lon)


def nearby_stations(stations: list[dict], well_location: dict | None) -> list[dict]:
    """Eligible stations within 3 km (inclusive), nearest first, ties by station id.

    The first entry is the preselection; an empty list preselects nothing.
    """
    found = []
    for station in stations:
        distance = station_distance(station, well_location)
        if distance is not None and distance <= MAX_DISTANCE_KM:
            found.append({"station_id": station["station_id"], "distance_km": distance})
    return sorted(found, key=lambda s: (s["distance_km"], s["station_id"]))


def station_series(daily_levels: list[dict], station_id: str, today: date) -> dict:
    """``{day: depth}`` of valid daily medians up to ``today``.

    A row with a null median or ``n_readings`` 0 is missing. Flagged readings are
    already excluded from the median by the producer. Impossible rows raise.
    """
    series, seen = {}, set()
    for row in daily_levels:
        if row.get("station_id", station_id) != station_id:
            continue
        day = parse_day(row.get("day"))
        if day is None:
            raise ValueError(f"bad day: {row.get('day')!r}")
        if day in seen:
            raise ValueError(f"duplicate day: {day}")
        seen.add(day)
        depth = row.get("median_depth_m")
        if depth is None or row.get("n_readings") == 0 or day > today:
            continue
        if not math.isfinite(depth) or depth <= 0:
            raise ValueError(f"daily depth must be a positive number: {depth!r}")
        series[day] = depth
    return series


def match_day(series: dict, measured: date) -> date | None:
    """Nearest valid station day within 3 days; a tie goes to the earlier day."""
    close = [d for d in series if abs((d - measured).days) <= MATCH_DAYS]
    return min(close, key=lambda d: (abs((d - measured).days), d), default=None)


def _recent_change(observed: dict | None, today: date) -> tuple[dict | None, str | None]:
    """The published observed change of the current warning, if usable."""
    if not observed or observed.get("observed_change_m") is None:
        return None, "recent_rate_unavailable"
    day = parse_day(observed.get("measurement_day"))
    change, days = observed["observed_change_m"], observed.get("observed_duration_days")
    if day is None or day > today or not math.isfinite(change) \
            or not isinstance(days, int) or not 12 <= days <= 16:
        raise ValueError(f"inconsistent observed change: {observed}")
    if (today - day).days > STALE_AFTER_DAYS:
        return None, "recent_rate_stale"
    return {"change_m": round3(change), "duration_days": days,
            "measurement_day": day.isoformat()}, None


def _outlook_state(outlook: dict | None, today: date) -> str | None:
    """``None`` when a released outlook is active (TRD 5.3.5), else the reason."""
    if not outlook or outlook.get("available") is not True:
        return "no_released_forecast"
    target, measured = parse_day(outlook.get("target_day")), \
        parse_day(outlook.get("measurement_day"))
    depth = outlook.get("predicted_depth_m")
    if target is None or measured is None or depth is None or not math.isfinite(depth) \
            or (target - measured).days != HORIZON_DAYS or measured > today:
        raise ValueError(f"inconsistent available outlook: {outlook}")
    if today > target or (today - measured).days > STALE_AFTER_DAYS:
        return "forecast_expired"
    return None


def recent_rate_what_if(dry_margin_m: float | None, change: dict | None,
                        change_reason: str | None, from_day: str | None) -> dict:
    """Days to the dry-risk depth "if the recent rate continued". Not a forecast."""
    result = {"state": None, "days": None, "rate_m_per_14_days": None, "from_day": None,
              "reason": None}
    if dry_margin_m is None:
        return {**result, "reason": "dry_margin_unavailable"}
    if dry_margin_m <= 0:
        return {**result, "state": "already_reached", "days": 0, "from_day": from_day}
    if change is None:
        return {**result, "reason": change_reason}
    per_14 = change["change_m"] * HORIZON_DAYS / change["duration_days"]
    result["rate_m_per_14_days"] = round3(per_14)
    if round(per_14, 6) < MIN_RATE_M_PER_14_DAYS:
        return {**result, "reason": "recent_rate_below_threshold"}
    days = round(dry_margin_m * change["duration_days"] / change["change_m"], 6)
    if days > WHAT_IF_CAP_DAYS:
        return {**result, "state": "more_than_60", "from_day": from_day}
    return {**result, "state": "days", "days": math.floor(days), "from_day": from_day}


def proposed_risk_band(p_dry: float | None, dry_margin_target_m: float | None,
                       yield_margin_target_m: float | None) -> str:
    """The "(proposal)" table of TRD 5.7.4. NOT APPROVED.

    Open choice: every margin is the day-14 margin. Without a probability and a
    day-14 dry margin nothing is assessable, so "low" is never a default.
    """
    if p_dry is None or dry_margin_target_m is None:
        return "not_assessable"
    if not 0 <= p_dry <= 1:
        raise ValueError(f"probability outside 0 to 1: {p_dry}")
    if p_dry >= 0.5 or dry_margin_target_m < 2:
        return "high"
    if p_dry >= 0.2 or dry_margin_target_m < 5 or (
            yield_margin_target_m is not None and yield_margin_target_m < 2):
        return "elevated"
    return "low"


def _empty(mode: str, reasons: list, caveats: list) -> dict:
    """Every key of the output, all values null."""
    return {
        "contract": CONTRACT, "mode": mode, "reasons": reasons, "input_errors": {},
        "inputs": None, "station": None, "station_level": None,
        "offset": {"offset_m": None, "resting_day": None, "station_day": None,
                   "station_depth_m": None, "day_difference": None, "resting_age_days": None},
        "drawdown": {"drawdown_m": None, "known": False},
        "estimate": {"pumping_level_m": None, "station_day": None},
        "current": {"dry_risk_depth_m": None, "dry_margin_m": None, "dry_basis": None,
                    "dry_reason": "no_well_estimate", "yield_risk_depth_m": None,
                    "yield_margin_m": None, "yield_reason": "no_well_estimate"},
        "target": {"day": None, "pumping_level_m": None, "dry_margin_m": None,
                   "yield_margin_m": None, "reason": "no_well_estimate"},
        "probability": {"dry": None, "yield": None, "n_errors": None,
                        "reason": "no_well_estimate"},
        "risk_band": None, "risk_band_reason": "risk_bands_unapproved",
        "recent_rate": {"state": None, "days": None, "rate_m_per_14_days": None,
                        "from_day": None, "reason": "dry_margin_unavailable"},
        "unapproved_applied": [], "caveats": caveats,
    }


def evaluate(request: dict, unapproved: tuple = ()) -> dict:
    """The Borewell check result for one request (docs/BorewellContract.md)."""
    unknown = set(unapproved) - set(UNAPPROVED_FLAGS)
    if unknown:
        raise ValueError(f"unknown unapproved flags: {sorted(unknown)}")
    today_text, draft = request["today"], request["draft"]
    errors = validate_draft(draft, today_text)
    today = parse_day(today_text)
    general = ["hard_rock", "station_not_your_well", "mechanical_faults", "general_guidance"]
    station = request.get("station")
    outlook_reason = _outlook_state(request.get("outlook"), today)
    bands_on = RISK_BAND_FLAG in unapproved

    def finish(result):
        result["probability"]["reason"] = outlook_reason or (
            "no_well_estimate" if result["mode"] != WELL_ESTIMATE
            else "probability_not_implemented")
        if bands_on:
            result["risk_band"] = proposed_risk_band(None, None, None)
            result["risk_band_reason"] = "probability_unavailable"
            result["unapproved_applied"] = [
                f for f in UNAPPROVED_FLAGS
                if f == RISK_BAND_FLAG or f in result["unapproved_applied"]]
        return result

    if errors:
        result = _empty(INVALID, ["invalid_input"], general)
        result["input_errors"] = errors
        return finish(result)

    inputs = normalize_inputs(draft)
    resting, pumping = inputs["resting_level_m"], inputs["pumping_level_m"]
    known = resting is not None and pumping is not None
    if station is None:
        result = _empty(UNAVAILABLE, ["no_station"], general)
        result["inputs"] = inputs
        return finish(result)

    location = request.get("well_location")
    distance = station_distance(station, location)
    status = station["coord_status"]
    usable = status in ELIGIBLE_COORDS and station.get("display_latitude") is not None \
        and station.get("display_longitude") is not None
    described = {"station_id": station["station_id"],
                 "display_name": station.get("display_name"), "coord_status": status,
                 "position": ("confirmed" if status == "confirmed" else "reported_unverified")
                 if usable else "unavailable",
                 "distance_km": distance}
    series = station_series(request.get("daily_levels") or [], station["station_id"], today)
    blocking = []
    if distance is not None and distance > MAX_DISTANCE_KM:
        blocking.append("station_beyond_3km")
    if not series:
        blocking.append("no_station_level")
    if blocking:
        result = _empty(UNAVAILABLE, blocking, general)
        result.update(inputs=inputs, station=described)
        return finish(result)

    latest = max(series)
    age = (today - latest).days
    stale = age > STALE_AFTER_DAYS
    change, change_reason = _recent_change(request.get("observed"), today)
    level = {"day": latest.isoformat(), "depth_m": round3(series[latest]), "age_days": age,
             "stale": stale, "recent_change": change}

    reasons, offset, estimate = [], None, None
    if not usable:
        reasons.append("station_position_unavailable")
    elif location is None:
        reasons.append("well_location_unavailable")
    if stale:
        reasons.append("station_stale")
    if resting is None:
        reasons.append("no_resting_level")
    else:
        measured = parse_day(inputs["resting_day"])
        matched = match_day(series, measured)
        if matched is None:
            reasons.append("no_station_reading_within_3_days")
        elif not reasons:
            offset = round3(resting - series[matched])
            drawdown = round3(pumping - resting) if known else 0.0
            estimate = round3(series[latest] + offset + drawdown)
            if estimate < 0:
                reasons.append("estimate_above_ground")

    mode = CONTEXT_ONLY if reasons else WELL_ESTIMATE
    caveats = list(general)
    if mode == CONTEXT_ONLY:
        caveats.append("context_only")
    if not known:
        caveats.append("drawdown_unknown")
    if not inputs["water_struck_depths_m"]:
        caveats.append("fractures_unknown")
    if status == "plausible" and usable:
        caveats.append("position_unverified")
    if stale:
        caveats.append("station_stale")
    result = _empty(mode, reasons, caveats)
    result.update(inputs=inputs, station=described, station_level=level)
    result["drawdown"] = {"drawdown_m": round3(pumping - resting) if known else None,
                          "known": known}
    if mode == CONTEXT_ONLY:
        return finish(result)

    result["offset"] = {
        "offset_m": offset, "resting_day": inputs["resting_day"],
        "station_day": matched.isoformat(), "station_depth_m": round3(series[matched]),
        "day_difference": (matched - measured).days,
        "resting_age_days": (today - measured).days}
    result["estimate"] = {"pumping_level_m": estimate, "station_day": latest.isoformat()}

    struck = inputs["water_struck_depths_m"]
    current = result["current"]
    if SUBMERGENCE_FLAG in unapproved:
        submerged = round3(inputs["pump_depth_m"] - PROPOSED_SUBMERGENCE_M)
        critical = min([submerged] + struck[-1:])
        current.update(
            dry_risk_depth_m=critical, dry_margin_m=round3(critical - estimate),
            dry_basis="deepest_water_struck" if struck and struck[-1] < submerged
            else "pump_submergence", dry_reason=None)
        result["unapproved_applied"] = [SUBMERGENCE_FLAG]
    else:
        current["dry_reason"] = "submergence_allowance_unapproved"
    below = [d for d in struck if d > estimate]
    if below:
        current.update(yield_risk_depth_m=below[0],
                       yield_margin_m=round3(below[0] - estimate), yield_reason=None)
    else:
        current["yield_reason"] = "level_at_or_below_all_water_struck" if struck \
            else "water_struck_unknown"

    target = result["target"]
    if outlook_reason:
        target["reason"] = outlook_reason
    else:
        outlook = request["outlook"]
        later = round3(outlook["predicted_depth_m"] + offset
                       + (result["drawdown"]["drawdown_m"] or 0.0))
        target.update(day=outlook["target_day"], pumping_level_m=later, reason=None)
        if current["dry_risk_depth_m"] is not None:
            target["dry_margin_m"] = round3(current["dry_risk_depth_m"] - later)
        if current["yield_risk_depth_m"] is not None:
            target["yield_margin_m"] = round3(current["yield_risk_depth_m"] - later)

    result["recent_rate"] = recent_rate_what_if(
        current["dry_margin_m"], change, change_reason, latest.isoformat())
    return finish(result)
