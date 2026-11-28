"""M1B-07: assemble the station evaluation. Pure functions over one daily series.

Order is fixed: configuration selection on development data only; then
calibration; then evaluation; then the live forecast and warning.
"""

import numpy as np
import pandas as pd

from . import backtest, evidence, intervals, model, warnings_eval, watch
from .features import TARGET, cutoff_row, history, training_rows
from .validation import OK


def resolve_feature_set(series: pd.Series, params: dict, minimum: int, cutoff) -> dict:
    """Drop the long lags only if they leave too few training rows (TRD 5.2)."""
    if (params["feature_set"] == "long"
            and len(training_rows(series, "long", cutoff)) < minimum):
        return {**params, "feature_set": "core"}
    return params


def plateau_diagnostic(series: pd.Series, results: pd.DataFrame, band) -> dict | None:
    """Errors split by whether the cutoff or target level lies in the plateau band.

    A diagnostic only: the split uses the target level, and official metrics use
    every scored cutoff.
    """
    if not band:
        return None
    low, high = band
    data = backtest.scored(results)
    inside = lambda days: series.reindex(days).between(low - 1e-9, high + 1e-9).to_numpy()  # noqa: E731
    involved = inside(data["cutoff"]) | inside(data["target_day"])

    def summary(mask):
        part = data[mask]
        if not len(part):
            return {"cutoffs": 0, "mae_xgb_m": None, "mae_persistence_m": None, "ratio": None}
        xgb = float((part["actual_change_m"] - part["predicted_change_m"]).abs().mean())
        base = float(part["actual_change_m"].abs().mean())
        return {"cutoffs": len(part), "mae_xgb_m": xgb, "mae_persistence_m": base,
                "ratio": xgb / base if base else None}

    return {"band_m": [low, high], "all_official": summary(np.ones(len(data), dtype=bool)),
            "plateau_involved": summary(involved), "without_plateau": summary(~involved)}


def reference_analysis(series: pd.Series, readings: pd.DataFrame) -> dict:
    """Reference sample sizes, severity-cap effect and decline size against noise."""
    valid = series.dropna()
    rows = []
    for t0 in valid.index:
        observed = watch.observed_trigger(series, t0)
        t = observed.trigger
        rows.append({"day": t0, "state": t.state, "n": t.reference_n, "years": t.reference_years,
                     "percentile": t.percentile, "change": t.change_m, "band": t.severity_band,
                     "capped": t.severity_capped, "reason": t.reason})
    table = pd.DataFrame(rows)
    eligible = table[table["state"] != watch.UNAVAILABLE]
    by_month = {}
    for (year, month), group in eligible.groupby([eligible["day"].dt.year,
                                                  eligible["day"].dt.month]):
        by_month[f"{year}-{month:02d}"] = {
            "days": len(group), "median_reference_n": float(group["n"].median()),
            "min_reference_n": int(group["n"].min())}
    unusual = eligible[eligible["state"] == watch.UNUSUAL]
    uncapped = [watch.severity(round(p, 6), 10 ** 9)[0] for p in unusual["percentile"]]
    changes = (series.shift(-14) - series).dropna().abs()
    ok = readings[readings["quality_flag"] == OK]
    spread = ok.groupby(ok["measured_at"].dt.normalize())["depth_m"].agg(["std", "count"])
    spread = spread[spread["count"] >= 3]["std"]
    high_percentile = eligible[eligible["percentile"] >= watch.UNUSUAL_PERCENTILE]
    count = lambda values: {str(b): int(sum(v == b for v in values)) for b in (1, 2, 3)}  # noqa: E731
    return {
        "observed_trigger_days": {k: int(v) for k, v in table["state"].value_counts().items()},
        "unavailable_reasons": {k: int(v) for k, v in
                                table.loc[table["state"] == watch.UNAVAILABLE, "reason"]
                                .value_counts().items()},
        "reference_sizes_by_month": by_month,
        "reference_n_quantiles": {str(q): float(eligible["n"].quantile(q))
                                  for q in (0.0, 0.25, 0.5, 0.75, 1.0)} if len(eligible) else {},
        "severity_cap": {
            "unusual_days": len(unusual), "capped_days": int(unusual["capped"].astype(bool).sum()),
            "bands_without_cap": count(uncapped), "bands_with_cap": count(list(unusual["band"])),
        },
        "minimum_decline": {
            "abs_14d_change_quantiles_m": {str(q): float(changes.quantile(q))
                                           for q in (0.1, 0.25, 0.5, 0.75, 0.9)},
            "share_abs_14d_change_below_0_10": float((changes < watch.MIN_DECLINE_M).mean()),
            "within_day_std_median_m": float(spread.median()) if len(spread) else None,
            "within_day_std_p90_m": float(spread.quantile(0.9)) if len(spread) else None,
            "days_at_p90_or_more": len(high_percentile),
            "of_which_rejected_by_minimum_decline":
                int((high_percentile["state"] == watch.NORMAL).sum()),
        },
    }


def evidence_sensitivity(series: pd.Series, cutoffs, skill: float | None) -> dict:
    """Band changes under shifts of 0.1 between evidence weights, at issue age 0."""
    shifts = {"observed": [(0.6, 0.4), (0.4, 0.6)],
              "forecast_skill_weight": [0.2, 0.4]}
    scores, changed = [], {"observed": 0, "forecast": 0}
    for cutoff in cutoffs:
        share, _ = evidence.completeness(series, cutoff)
        base = evidence.observed_evidence(1.0, share)
        scores.append(base)
        alternatives = [evidence.round_half_up(100 * (f * 1.0 + c * share))
                        for f, c in shifts["observed"]]
        changed["observed"] += any(evidence.band(a) != evidence.band(base) for a in alternatives)
        if skill is not None:
            forecast = evidence.forecast_evidence(1.0, share, skill)
            part = evidence.skill_component(skill)
            others = [evidence.round_half_up(
                100 * ((1 - w) / 2 + (1 - w) / 2 * share + w * part))
                for w in shifts["forecast_skill_weight"]]
            changed["forecast"] += any(evidence.band(a) != evidence.band(forecast)
                                       for a in others)
    return {
        "cutoffs": len(scores),
        "observed_score_range": [min(scores), max(scores)] if scores else None,
        "cutoffs_changing_band_observed": changed["observed"],
        "cutoffs_changing_band_forecast": changed["forecast"] if skill is not None else None,
        "note": "One station, so ranking changes can't be measured; band changes are reported.",
    }


def live_outlook_and_warning(series: pd.Series, params: dict, gate: dict, interval: dict,
                             config: dict, issue_day) -> tuple[dict, dict, dict]:
    """Train on everything known at ``t0`` and issue the latest outlook and warning.

    A failed gate or implausible output leaves the outlook unavailable; no
    predicted value is reported then. Returns ``(outlook, warning, training)``.
    """
    t0 = series.last_valid_index()
    seen = history(series, t0)
    params = resolve_feature_set(seen, params, config["min_training_rows"], t0)
    rows = training_rows(seen, params["feature_set"], t0)
    row = cutoff_row(seen, params["feature_set"], t0)
    booster, change, reason = None, None, None
    if len(rows) >= config["min_training_rows"]:
        booster = model.train(rows, params, config["fixed_params"], config["seed"])
    if gate["outcome"] != "passed":
        reason = gate["reason"]
    elif booster is None:
        reason = f"Only {len(rows)} training rows (minimum {config['min_training_rows']})"
    elif row is None:
        reason = "A required daily level is missing before the latest reading"
    else:
        value = model.predict(booster, row, params["feature_set"])
        if backtest.implausible(float(seen[t0]), value,
                                backtest.largest_observed_change(seen, t0),
                                config["implausible_factor"]):
            reason = "implausible forecast"
        else:
            change = value
    latest = float(seen[t0])
    shown = change is not None and interval["available"]
    outlook = {
        "measurement_day": str(t0.date()), "latest_depth_m": latest,
        "target_day": str((t0 + pd.Timedelta(days=14)).date()),
        "available": change is not None, "unavailable_reason": reason,
        "predicted_change_m": change,
        "predicted_depth_m": None if change is None else latest + change,
        "interval_lo_m": latest + change + interval["lower_offset_m"] if shown else None,
        "interval_hi_m": latest + change + interval["upper_offset_m"] if shown else None,
    }

    stale = watch.is_stale(t0, issue_day)
    observed = watch.observed_trigger(seen, t0)
    forecast = watch.forecast_trigger(seen, t0, change, reason)
    decision = watch.decide(observed.trigger.state, forecast.state, stale, t0)
    age = (pd.Timestamp(issue_day) - t0).days
    fresh = evidence.freshness(age)
    complete, missing = evidence.completeness(seen, t0)
    observed_score = (evidence.observed_evidence(fresh, complete)
                      if observed.trigger.state != watch.UNAVAILABLE else None)
    forecast_score = (evidence.forecast_evidence(fresh, complete, gate["skill"])
                      if forecast.state != watch.UNAVAILABLE else None)
    watching = decision["status"] == watch.WATCH
    severity_band, capped = (watch.overall_severity(observed.trigger, forecast)
                             if watching else (None, False))
    score = evidence.headline(
        observed.trigger.severity_band if watching else None, observed_score,
        forecast.severity_band if watching else None, forecast_score)
    evidence_band = None if score is None else evidence.band(score)
    warning = {
        "issue_day": str(pd.Timestamp(issue_day).date()), "measurement_day": str(t0.date()),
        "latest_depth_m": latest,
        "baseline_day": None if observed.baseline_day is None
        else str(observed.baseline_day.date()),
        "baseline_depth_m": observed.baseline_depth_m,
        "observed_duration_days": observed.duration_days,
        "observed_window_valid_days": observed.window_valid_days,
        "observed": observed.trigger.as_dict(), "forecast": forecast.as_dict(),
        "stale": stale, **decision,
        "severity_band": severity_band, "severity_capped": capped,
        "observed_evidence": observed_score, "forecast_evidence": forecast_score,
        "headline_evidence": score, "evidence_band": evidence_band,
        "evidence_reason": (f"Input {age} days old at issue; "
                            f"{missing} of the 28 days to {t0.date()} had no valid reading"),
        "missing_days_28": missing,
        "status_reason": "; ".join(filter(None, [
            f"Observed: {observed.trigger.state}"
            + (f" ({observed.trigger.reason})" if observed.trigger.reason else ""),
            f"Forecast: {forecast.state}"
            + (f" ({forecast.reason})" if forecast.reason else "")])),
        "action_text": evidence.action_text(decision["status"], evidence_band),
        "is_new_watch": watching,
        "output_note": "local evaluation output; not published",
    }
    training = {"params": params, "training_cutoff": str(t0.date()), "rows": rows,
                "booster": booster, "target_column": TARGET}
    return outlook, warning, training


def evaluate_station(series: pd.Series, readings: pd.DataFrame, config: dict, issue_day,
                     plateau_band=None, on_frozen=None) -> dict:
    """Full M1B evaluation of one station. ``on_frozen`` runs after selection."""
    selection, _ = backtest.select_configuration(
        backtest.period_series(series, "development"), config)
    params = selection["chosen"]
    if on_frozen:
        on_frozen(selection)
    development = backtest.run_period(series, "development", params, config)
    calibration = backtest.run_period(series, "calibration", params, config)
    evaluation = backtest.run_period(series, "evaluation", params, config)
    gate = backtest.release_gate(evaluation, config)
    interval = intervals.prediction_interval(calibration, evaluation, config)
    rows, ineligible = warnings_eval.evaluate(series, evaluation,
                                              gate["outcome"] == "passed", config)
    outlook, warning, training = live_outlook_and_warning(
        series, params, gate, interval, config, issue_day)
    results = {"development": development, "calibration": calibration, "evaluation": evaluation}
    return {
        "selection": selection,
        "results": results,
        "metrics": {name: backtest.error_metrics(table) for name, table in results.items()},
        "gate": gate,
        "interval": interval,
        "error_quantiles": intervals.error_quantiles(calibration, gate["outcome"] == "passed"),
        "plateau": {name: plateau_diagnostic(series, table, plateau_band)
                    for name, table in results.items()},
        "warning_rows": rows,
        "warning_evaluation": warnings_eval.summarise(series, rows, ineligible),
        "reference_analysis": reference_analysis(series, readings),
        "evidence_sensitivity": evidence_sensitivity(
            series, list(rows["cutoff"]),
            gate["skill"] if gate["outcome"] == "passed" else None),
        "outlook": outlook,
        "warning": warning,
        "training": training,
    }
