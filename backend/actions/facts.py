"""Fact names, types and units (CT-07 proposal; TRD section 5.8 names the facts).

``None`` and an absent key mean the same thing: the fact is unknown.
Depths and margins are metres (depths below ground), areas square metres.
"""

import math
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

LEVELS = ("low", "medium", "high")
STATUSES = ("watch", "no_unusual_decline", "insufficient_data")


class FactError(ValueError):
    pass


def _enum(*values):
    return lambda value: isinstance(value, str) and value in values


def _number(low=None, high=None):
    def check(value):
        return (isinstance(value, (int, float)) and not isinstance(value, bool)
                and math.isfinite(value) and (low is None or value >= low)
                and (high is None or value <= high))
    return check


def _integer(low, high=None):
    in_range = _number(low, high)
    return lambda value: isinstance(value, int) and in_range(value)


def _boolean(value):
    return isinstance(value, bool)


AREA_FACTS = {
    "status": _enum(*STATUSES),
    "trigger": _enum("observed", "forecast", "both"),
    "severity_band": _integer(1, 3),
    "evidence_band": _enum(*LEVELS),
    "needs_verification": _boolean,
    "season_depth_percentile": _number(0, 100),
    "l0_stress": _enum("high", "elevated", "normal", "not_assessable"),
    "month": _integer(1, 12),
    "season": _enum("pre_monsoon", "monsoon", "post_monsoon"),
    "exploitation_category": _enum("safe", "semi_critical", "critical", "over_exploited", "saline"),
    "station_depth_m": _number(0),
    "near_zero_persistence": _boolean,
}

# Browser only. The area evaluator rejects every one of these.
SOCIETY_FACTS = {
    "l1_band": _enum("high", "elevated", "low", "not_assessable"),
    "l1_margin_dry_m": _number(),
    "l1_margin_yield_m": _number(),
    "roof_area_m2": _number(0),
    "open_land": _boolean,
    "has_harvesting_structure": _boolean,
    "has_stp": _boolean,
    "tanker_use": _boolean,
    "borewell_count": _integer(0),
}


def season_of(month: int) -> str:
    if 2 <= month <= 5:
        return "pre_monsoon"
    return "monsoon" if 6 <= month <= 9 else "post_monsoon"


def _checked(facts: dict, allowed: dict) -> dict:
    unknown = set(facts) - set(allowed)
    if unknown:
        raise FactError(f"unknown facts for this scope: {sorted(unknown)}")
    known = {name: value for name, value in facts.items() if value is not None}
    for name, value in known.items():
        if not allowed[name](value):
            raise FactError(f"invalid {name}: {value!r}")
    return known


def area_facts(facts: dict) -> dict:
    """Validated area facts with ``season`` and ``needs_verification`` derived.

    A Watch needs verification unless the caller says otherwise: no contract
    carries a verification field yet (decision D-09).
    """
    known = _checked(facts, AREA_FACTS)
    if "status" not in known:
        raise FactError("status is required")
    if "month" not in known:
        raise FactError("month is required")
    season = season_of(known["month"])
    if known.setdefault("season", season) != season:
        raise FactError("season does not match month")
    watching = known["status"] == "watch"
    if watching and "severity_band" not in known:
        raise FactError("a Watch needs a severity band")
    if not watching and ("severity_band" in known or "trigger" in known):
        raise FactError("severity band and trigger are only valid for a Watch")
    if not watching and known.get("needs_verification"):
        raise FactError("only a Watch can need verification")
    known.setdefault("needs_verification", watching)
    return known


def society_facts(facts: dict) -> dict:
    return _checked(facts, SOCIETY_FACTS)


def facts_from_warning(warning: dict, *, needs_verification: bool | None = None,
                       exploitation_category: str | None = None,
                       near_zero_persistence: bool | None = None) -> dict:
    """Area facts from one ``issued_warnings`` row, using values as issued.

    ``month`` is the IST month of ``issued_at``.
    """
    issued = datetime.fromisoformat(warning["issued_at"])
    if issued.tzinfo is None:
        raise FactError("issued_at needs a time zone")
    names = ("status", "trigger", "severity_band", "evidence_band",
             "season_depth_percentile", "l0_stress")
    facts = {name: warning.get(name) for name in names}
    facts.update(month=issued.astimezone(IST).month,
                 station_depth_m=warning.get("latest_depth_m"),
                 needs_verification=needs_verification,
                 exploitation_category=exploitation_category,
                 near_zero_persistence=near_zero_persistence)
    depth = facts["station_depth_m"]
    if depth is not None and depth < 0:
        facts["station_depth_m"] = None
    return area_facts(facts)
