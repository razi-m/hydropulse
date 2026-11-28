"""M1B-06: evidence quality (TRD section 5.4). Pure functions.

Evidence quality describes the inputs behind a trigger. It is not a probability.
Freshness age is counted in whole days between the input day and the issue day.
"""

import math

import pandas as pd

from .features import history

OBSERVED_WEIGHTS = {"freshness": 0.50, "completeness": 0.50}
FORECAST_WEIGHTS = {"freshness": 0.35, "completeness": 0.35, "skill": 0.30}
COMPLETENESS_DAYS = 28
SKILL_FULL_MARKS = 0.3
HIGH, MEDIUM, LOW = "high", "medium", "low"


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


def freshness(age_days: float) -> float:
    """1 up to two days old, falling linearly to 0 at seven days."""
    return _clamp((7.0 - age_days) / 5.0)


def completeness(series: pd.Series, t0) -> tuple[float, int]:
    """Share of the 28 days to ``t0`` with a daily level, and the missing count."""
    t0 = pd.Timestamp(t0)
    window = history(series, t0).loc[t0 - pd.Timedelta(days=COMPLETENESS_DAYS - 1):t0]
    valid = int(window.notna().sum())
    return valid / COMPLETENESS_DAYS, COMPLETENESS_DAYS - valid


def skill_component(skill: float) -> float:
    return _clamp(skill / SKILL_FULL_MARKS)


def round_half_up(score: float) -> int:
    return int(math.floor(round(score, 9) + 0.5))


def weighted_score(components: dict, weights: dict) -> int:
    return round_half_up(100.0 * sum(weights[k] * components[k] for k in weights))


def observed_evidence(fresh: float, complete: float) -> int:
    return weighted_score({"freshness": fresh, "completeness": complete}, OBSERVED_WEIGHTS)


def forecast_evidence(fresh: float, complete: float, skill: float) -> int:
    return weighted_score({"freshness": fresh, "completeness": complete,
                           "skill": skill_component(skill)}, FORECAST_WEIGHTS)


def band(score: int) -> str:
    if score >= 75:
        return HIGH
    return MEDIUM if score >= 50 else LOW


def headline(observed_band: int | None, observed_score: int | None,
             forecast_band: int | None, forecast_score: int | None) -> int | None:
    """Evidence score of the trigger that set the severity.

    ``*_band`` is the severity band of an unusual trigger, otherwise ``None``.
    If both share the top band, the higher score. Without a Watch, the observed
    score, else the forecast score.
    """
    unusual = [(b, s) for b, s in ((observed_band, observed_score),
                                   (forecast_band, forecast_score))
               if b is not None and s is not None]
    if unusual:
        top = max(b for b, _ in unusual)
        return max(s for b, s in unusual if b == top)
    return observed_score if observed_score is not None else forecast_score


def ranking_key(item: dict):
    """Deterministic ordering of TRD 5.4.

    ``item`` holds status, severity_band, headline_evidence, other_evidence,
    display_name and station_id.
    """
    group = {"watch": 0, "insufficient_data": 1, "no_unusual_decline": 2}[item["status"]]
    missing_last = lambda v: float("inf") if v is None else -v  # noqa: E731
    return (group, missing_last(item.get("severity_band")),
            missing_last(item.get("headline_evidence")),
            missing_last(item.get("other_evidence")), item["display_name"], item["station_id"])


def action_text(status: str, evidence_band: str | None) -> str:
    """M1B-M1C fallback actions (TRD 5.5)."""
    if status == "watch":
        if evidence_band == LOW:
            return ("Signal needs verification. Compare with your own borewell readings "
                    "before acting.")
        return "Check recent borewell output and review backup supply options for the coming weeks."
    if status == "no_unusual_decline":
        return "No action needed now. Keep monitoring."
    return ("Recent readings are missing or not enough history exists. Treat this area's status "
            "as unknown.")
