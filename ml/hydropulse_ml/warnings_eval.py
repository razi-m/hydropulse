"""M1B-06: retrospective warning evaluation (TRD section 5.3.6). Pure functions.

Evaluated at every weekly evaluation cutoff whose realised event can be judged.
Implementation choice for lead time (the TRD leaves the search range open): the
forecast's first unusual cutoff is searched inside the event; the observed
trigger's first unusual cutoff from the event's start to 14 days after its last
cutoff, because a measured 14-day decline appears later.
"""

import pandas as pd

from . import watch
from .backtest import SCORED, weekly_cutoffs
from .features import history

HIT, FALSE_ALARM, MISS, QUIET = "hit", "false_alarm", "miss", "correct_quiet"
NO_FORECAST = "forecast_unavailable"
COLUMNS = ["cutoff", "actual_change_m", "event", "observed_state", "forecast_state",
           "forecast_unavailable_reason", "outcome", "reference_n", "reference_years"]


def outcome(forecast_state: str, event: bool) -> str:
    if forecast_state == watch.UNAVAILABLE:
        return NO_FORECAST
    if forecast_state == watch.UNUSUAL:
        return HIT if event else FALSE_ALARM
    return MISS if event else QUIET


def evaluate(series: pd.Series, evaluation: pd.DataFrame, gate_passed: bool, config: dict):
    """Returns ``(rows, number of cutoffs without an eligible reference)``."""
    predictions = evaluation.set_index("cutoff")
    rows, ineligible = [], 0
    horizon = pd.Timedelta(days=watch.HORIZON_DAYS)
    for cutoff in weekly_cutoffs(series, "evaluation", config["cutoff_weekday"]):
        actual = float(series[cutoff + horizon] - series[cutoff])
        seen = history(series, cutoff)
        values, years = watch.reference_changes(seen, cutoff, cutoff + horizon,
                                                watch.HORIZON_DAYS)
        realised = watch.classify(actual, values, years)
        if realised.state == watch.UNAVAILABLE:
            ineligible += 1
            continue
        predicted, reason = None, None
        record = predictions.loc[cutoff] if cutoff in predictions.index else None
        if not gate_passed:
            reason = "release gate failed"
        elif record is None or record["status"] != SCORED:
            reason = "no model prediction"
        elif record["implausible"]:
            reason = "implausible forecast"
        else:
            predicted = float(record["predicted_change_m"])
        forecast = watch.forecast_trigger(seen, cutoff, predicted, reason)
        event = realised.state == watch.UNUSUAL
        rows.append({
            "cutoff": cutoff, "actual_change_m": actual, "event": event,
            "observed_state": watch.observed_trigger(seen, cutoff).trigger.state,
            "forecast_state": forecast.state,
            "forecast_unavailable_reason": forecast.reason
            if forecast.state == watch.UNAVAILABLE else None,
            "outcome": outcome(forecast.state, event),
            "reference_n": realised.reference_n, "reference_years": realised.reference_years,
        })
    return pd.DataFrame(rows, columns=COLUMNS), ineligible


def events(rows: pd.DataFrame) -> list[list[pd.Timestamp]]:
    """Runs of weekly cutoffs, seven days apart, whose realised outcome was unusual."""
    grouped: list = []
    for cutoff in sorted(rows.loc[rows["event"].astype(bool), "cutoff"]):
        if grouped and (cutoff - grouped[-1][-1]).days == 7:
            grouped[-1].append(cutoff)
        else:
            grouped.append([cutoff])
    return grouped


def lead_times(series: pd.Series, rows: pd.DataFrame) -> list[dict]:
    by_cutoff = rows.set_index("cutoff")
    result = []
    for event in events(rows):
        forecast = next((c for c in event
                         if by_cutoff.at[c, "forecast_state"] == watch.UNUSUAL), None)
        observed, cursor = None, event[0]
        while cursor <= event[-1] + pd.Timedelta(days=watch.HORIZON_DAYS):
            if (pd.notna(series.get(cursor, float("nan")))
                    and watch.observed_trigger(series, cursor).trigger.state == watch.UNUSUAL):
                observed = cursor
                break
            cursor += pd.Timedelta(days=7)
        day = lambda v: None if v is None else str(v.date())  # noqa: E731
        result.append({
            "first_cutoff": day(event[0]), "last_cutoff": day(event[-1]), "cutoffs": len(event),
            "first_forecast_unusual": day(forecast), "first_observed_unusual": day(observed),
            "lead_days": (observed - forecast).days
            if observed is not None and forecast is not None else None,
        })
    return result


def summarise(series: pd.Series, rows: pd.DataFrame, ineligible: int) -> dict:
    counts = {k: int((rows["outcome"] == k).sum())
              for k in (HIT, FALSE_ALARM, MISS, QUIET, NO_FORECAST)}
    ratio = lambda a, b: a / b if b else None  # noqa: E731
    unforecast = rows[rows["outcome"] == NO_FORECAST]
    observed = rows[rows["observed_state"] != watch.UNAVAILABLE]
    return {
        "cutoffs_evaluated": len(rows), "cutoffs_without_eligible_reference": ineligible,
        "realised_unusual_cutoffs": int(rows["event"].astype(bool).sum()),
        "outcomes": counts,
        "events_without_forecast": int(unforecast["event"].astype(bool).sum()),
        "precision": ratio(counts[HIT], counts[HIT] + counts[FALSE_ALARM]),
        "recall": ratio(counts[HIT], counts[HIT] + counts[MISS]),
        "observed_trigger_at_cutoffs": {
            "available": len(observed),
            "unusual": int((observed["observed_state"] == watch.UNUSUAL).sum()),
        },
        "events": lead_times(series, rows),
        "label": "retrospective (latest-revision data)",
    }
