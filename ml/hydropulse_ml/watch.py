"""M1B-05: Watch rule and severity (TRD section 5.3). Pure functions.

Positive change means the water level is falling. Implementation choices where
the TRD is silent:

* 29 February anchors on 28 February in non-leap years.
* Distinct "prior years" are counted by season instance. Reference days that
  belong to the instance of the current year (a window wrapping back over New
  Year) are counted with the previous year, so a wrap never adds a year.
* Changes and thresholds are compared after rounding to six decimals.
"""

import calendar
from dataclasses import asdict, dataclass

import pandas as pd

from .features import history

UNUSUAL, NORMAL, UNAVAILABLE = "unusual", "normal", "unavailable"
WATCH, NO_UNUSUAL, INSUFFICIENT = "watch", "no_unusual_decline", "insufficient_data"
HORIZON_DAYS = 14
STALE_AFTER_DAYS = 7
SEASON_HALF_WINDOW = 15
MIN_REFERENCE_YEARS = 2
MIN_REFERENCE_VALUES = 10
UNUSUAL_PERCENTILE = 90.0
MIN_DECLINE_M = 0.10
BASELINE_OFFSETS = (0, -1, 1, -2, 2)  # nearest first; ties go to the earlier day
MIN_VALID_IN_WINDOW = 10
WINDOW_DAYS = 15
BAND_PERCENTILES = ((3, 99.0), (2, 95.0), (1, 90.0))
BAND_MIN_REFERENCE = {1: MIN_REFERENCE_VALUES, 2: 20, 3: 50}


@dataclass(frozen=True)
class Trigger:
    state: str
    change_m: float | None = None
    percentile: float | None = None
    reference_n: int | None = None
    reference_years: int | None = None
    severity_band: int | None = None
    severity_capped: bool = False
    reason: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


def _anchor(year: int, month: int, day: int) -> pd.Timestamp:
    return pd.Timestamp(year, month, min(day, calendar.monthrange(year, month)[1]))


def reference_changes(series: pd.Series, t0, anchor, duration: int):
    """Realised changes of ``duration`` days ending near the anchor's day of year.

    Only end days before 1 January of the year of ``t0`` are used. Returns
    ``(values, distinct prior years)``.
    """
    t0, anchor = pd.Timestamp(t0), pd.Timestamp(anchor)
    seen = history(series, t0)
    if seen.empty:
        return [], 0
    boundary = pd.Timestamp(t0.year, 1, 1)
    values, years, used = [], set(), set()
    # One earlier instance too: a late-December window reaches into the first year of data.
    for year in range(seen.index.min().year - 1, t0.year + 1):
        centre = _anchor(year, anchor.month, anchor.day)
        for offset in range(-SEASON_HALF_WINDOW, SEASON_HALF_WINDOW + 1):
            end = centre + pd.Timedelta(days=offset)
            if end >= boundary or end in used:
                continue
            first = seen.get(end - pd.Timedelta(days=duration))
            last = seen.get(end)
            if first is None or last is None or pd.isna(first) or pd.isna(last):
                continue
            used.add(end)
            values.append(float(last - first))
            years.add(min(year, t0.year - 1))
    return values, len(years)


def midrank_percentile(change: float, reference: list[float]) -> float:
    value = round(change, 6)
    rounded = [round(r, 6) for r in reference]
    below = sum(r < value for r in rounded)
    equal = sum(r == value for r in rounded)
    return 100.0 * (below + 0.5 * equal) / len(rounded)


def severity(percentile: float, reference_n: int) -> tuple[int, bool]:
    """Band 1-3 and whether the small-sample cap lowered it."""
    raw = next(band for band, floor in BAND_PERCENTILES if percentile >= floor)
    band = raw
    while band > 1 and reference_n < BAND_MIN_REFERENCE[band]:
        band -= 1
    return band, band < raw


def classify(change: float, reference: list[float], years: int) -> Trigger:
    n = len(reference)
    if years < MIN_REFERENCE_YEARS or n < MIN_REFERENCE_VALUES:
        return Trigger(UNAVAILABLE, change_m=change, reference_n=n, reference_years=years,
                       reason="not enough past years")
    percentile = midrank_percentile(change, reference)
    unusual = (round(percentile, 6) >= UNUSUAL_PERCENTILE
               and round(change, 6) >= MIN_DECLINE_M)
    if not unusual:
        return Trigger(NORMAL, change, percentile, n, years)
    band, capped = severity(round(percentile, 6), n)
    return Trigger(UNUSUAL, change, percentile, n, years, band, capped,
                   "severity capped: small reference sample" if capped else None)


@dataclass(frozen=True)
class Observed:
    trigger: Trigger
    baseline_day: pd.Timestamp | None
    baseline_depth_m: float | None
    duration_days: int | None
    window_valid_days: int


def observed_trigger(series: pd.Series, t0) -> Observed:
    t0 = pd.Timestamp(t0)
    seen = history(series, t0)
    window = seen.loc[t0 - pd.Timedelta(days=WINDOW_DAYS - 1):t0]
    valid = int(window.notna().sum())
    unavailable = lambda reason: Observed(  # noqa: E731
        Trigger(UNAVAILABLE, reason=reason), None, None, None, valid)
    if valid < MIN_VALID_IN_WINDOW:
        return unavailable("too many gaps in the last 14 days")
    for offset in BASELINE_OFFSETS:
        day = t0 - pd.Timedelta(days=HORIZON_DAYS) + pd.Timedelta(days=offset)
        depth = seen.get(day)
        if depth is not None and pd.notna(depth):
            break
    else:
        return unavailable("no reading about 14 days earlier")
    duration = (t0 - day).days
    values, years = reference_changes(seen, t0, t0, duration)
    trigger = classify(float(seen[t0] - depth), values, years)
    return Observed(trigger, day, float(depth), duration, valid)


def forecast_trigger(series: pd.Series, t0, predicted_change: float | None,
                     unavailable_reason: str | None = None) -> Trigger:
    """Judge a 14-day forecast against prior-year 14-day changes around ``t0 + 14``."""
    if predicted_change is None or unavailable_reason:
        return Trigger(UNAVAILABLE, reason=unavailable_reason or "no forecast")
    t0 = pd.Timestamp(t0)
    values, years = reference_changes(series, t0, t0 + pd.Timedelta(days=HORIZON_DAYS),
                                      HORIZON_DAYS)
    return classify(predicted_change, values, years)


def is_stale(t0, issue_day) -> bool:
    return (pd.Timestamp(issue_day) - pd.Timestamp(t0)).days > STALE_AFTER_DAYS


def decide(observed: str, forecast: str, stale: bool = False, t0=None) -> dict:
    """The decision table of TRD 5.3.4."""
    states = (UNUSUAL, NORMAL, UNAVAILABLE)
    if observed not in states or forecast not in states:
        raise ValueError(f"unknown trigger state: {observed}, {forecast}")
    if stale:
        since = "" if t0 is None else f": no new readings since {pd.Timestamp(t0).date()}"
        return {"status": INSUFFICIENT, "trigger": None, "label": "Insufficient data" + since}
    if observed == UNUSUAL or forecast == UNUSUAL:
        if observed == forecast:
            trigger, label = "both", "Watch: observed and forecast decline"
        elif observed == UNUSUAL:
            trigger, label = "observed", "Watch: observed decline"
        else:
            trigger, label = "forecast", "Watch: forecast decline"
        return {"status": WATCH, "trigger": trigger, "label": label}
    labels = {
        (NORMAL, NORMAL): "No unusual decline detected (measured or forecast)",
        (NORMAL, UNAVAILABLE): "No unusual measured decline · Outlook unavailable",
        (UNAVAILABLE, NORMAL):
            "No unusual decline in the forecast · Measured evidence unavailable",
    }
    if (observed, forecast) in labels:
        return {"status": NO_UNUSUAL, "trigger": None, "label": labels[(observed, forecast)]}
    return {"status": INSUFFICIENT, "trigger": None, "label": "Insufficient data"}


def overall_severity(observed: Trigger, forecast: Trigger) -> tuple[int | None, bool]:
    """Highest band among unusual triggers, and whether that band was capped."""
    unusual = [t for t in (observed, forecast) if t.state == UNUSUAL]
    if not unusual:
        return None, False
    band = max(t.severity_band for t in unusual)
    return band, any(t.severity_capped for t in unusual if t.severity_band == band)
