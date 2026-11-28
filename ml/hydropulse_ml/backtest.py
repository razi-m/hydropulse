"""M1B-03: rolling-origin backtest, selection, gate (TRD section 5.2). Pure functions.

Each period is scored from a series that ends at the period's last target day, so
development work cannot read calibration or evaluation data. Cutoffs are weekly
on one weekday; the cutoff day must itself have a daily level.
"""

import itertools

import numpy as np
import pandas as pd

from . import benchmarks, model
from .feasibility import HORIZON_DAYS, PERIODS, non_overlapping
from .features import cutoff_row, history, training_rows

SCORED = "scored"
NO_FEATURES = "missing_lags"
TOO_FEW_ROWS = "too_few_training_rows"
RESULT_COLUMNS = ["period", "cutoff", "target_day", "status", "training_rows",
                  "last_training_target_day", "latest_depth_m", "actual_change_m",
                  "predicted_change_m", "persistence_change_m", "last_year_change_m",
                  "implausible"]


class PeriodError(ValueError):
    """A function received results from a period it must not read."""


def period_bounds(name: str, series: pd.Series) -> tuple[pd.Timestamp, pd.Timestamp]:
    """First cutoff and last target day; an open period ends at the last valid day."""
    first, last = PERIODS[name]
    end = series.last_valid_index() if last is None else pd.Timestamp(last)
    return pd.Timestamp(first), end


def period_series(series: pd.Series, name: str) -> pd.Series:
    """Everything a period may see: the series up to its last target day."""
    return history(series, period_bounds(name, series)[1])


def weekly_cutoffs(series: pd.Series, name: str, weekday: int) -> list[pd.Timestamp]:
    """Weekday cutoffs whose own day and target day both have a daily level.

    A cutoff whose target falls after the period's end is purged.
    """
    first, end = period_bounds(name, series)
    horizon = pd.Timedelta(days=HORIZON_DAYS)
    days = pd.date_range(first, end - horizon, freq="D") if end - horizon >= first else []
    return [d for d in days if d.weekday() == weekday
            and pd.notna(series.get(d, np.nan)) and pd.notna(series.get(d + horizon, np.nan))]


def largest_observed_change(series: pd.Series, cutoff) -> float | None:
    """Largest absolute 14-day change completed by the cutoff."""
    seen = history(series, cutoff)
    change = (seen - seen.shift(HORIZON_DAYS)).abs().dropna()
    return float(change.max()) if len(change) else None


def implausible(latest_depth: float, predicted_change: float, largest: float | None,
                factor: float) -> bool:
    if latest_depth + predicted_change <= 0:
        return True
    return largest is not None and abs(predicted_change) > factor * largest


def run_period(series: pd.Series, name: str, params: dict, config: dict) -> pd.DataFrame:
    """Retrain at every cutoff of one period and predict the day-14 change."""
    seen = period_series(series, name)
    rows = []
    for cutoff in weekly_cutoffs(seen, name, config["cutoff_weekday"]):
        feature_set = params["feature_set"]
        training = training_rows(seen, feature_set, cutoff)
        row = cutoff_row(seen, feature_set, cutoff)
        target = cutoff + pd.Timedelta(days=HORIZON_DAYS)
        record = {
            "period": name, "cutoff": cutoff, "target_day": target,
            "training_rows": len(training),
            "last_training_target_day": (training.index.max()
                                         + pd.Timedelta(days=HORIZON_DAYS)
                                         if len(training) else pd.NaT),
            "latest_depth_m": float(seen[cutoff]),
            "actual_change_m": float(seen[target] - seen[cutoff]),
            "predicted_change_m": np.nan,
            "persistence_change_m": benchmarks.persistence(seen, cutoff),
            "last_year_change_m": benchmarks.same_period_last_year(history(seen, cutoff), cutoff),
            "implausible": False,
        }
        if row is None:
            record["status"] = NO_FEATURES
        elif len(training) < config["min_training_rows"]:
            record["status"] = TOO_FEW_ROWS
        else:
            booster = model.train(training, params, config["fixed_params"], config["seed"])
            change = model.predict(booster, row, feature_set)
            record.update(status=SCORED, predicted_change_m=change, implausible=implausible(
                record["latest_depth_m"], change, largest_observed_change(seen, cutoff),
                config["implausible_factor"]))
        rows.append(record)
    result = pd.DataFrame(rows, columns=RESULT_COLUMNS)
    result["last_year_change_m"] = result["last_year_change_m"].astype("float64")
    return result


def scored(results: pd.DataFrame) -> pd.DataFrame:
    return results[results["status"] == SCORED]


def require_period(results: pd.DataFrame, name: str) -> None:
    first, last = PERIODS[name]
    outside = (results["period"] != name) | (results["cutoff"] < pd.Timestamp(first))
    if last is not None:
        outside |= results["target_day"] > pd.Timestamp(last)
    if outside.any():
        raise PeriodError(f"results outside the {name} period")


def error_metrics(results: pd.DataFrame) -> dict:
    """Day-14 MAE of the model and the benchmarks on the same scored cutoffs.

    The last-year benchmark exists for fewer cutoffs, so the model and
    persistence are also reported on that subset.
    """
    data = scored(results)
    mae = lambda x: float(np.mean(np.abs(x))) if len(x) else None  # noqa: E731
    actual = data["actual_change_m"]
    persistence = mae(actual - data["persistence_change_m"])
    xgb = mae(actual - data["predicted_change_m"])
    subset = data[data["last_year_change_m"].notna()]
    return {
        "cutoffs": len(results), "scored_cutoffs": len(data),
        "not_scored": {k: int(v) for k, v in
                       results.loc[results["status"] != SCORED, "status"].value_counts().items()},
        "non_overlapping_windows": len(non_overlapping(list(data["cutoff"]))),
        "first_scored_cutoff": str(data["cutoff"].min().date()) if len(data) else None,
        "last_scored_cutoff": str(data["cutoff"].max().date()) if len(data) else None,
        "mae_xgb_m": xgb, "mae_persistence_m": persistence,
        "ratio": xgb / persistence if xgb is not None and persistence else None,
        "bias_xgb_m": float((data["predicted_change_m"] - actual).mean()) if len(data) else None,
        "implausible_predictions": int(data["implausible"].sum()),
        "last_year_subset": {
            "cutoffs": len(subset),
            "mae_last_year_m": mae(subset["actual_change_m"] - subset["last_year_change_m"]),
            "mae_xgb_m": mae(subset["actual_change_m"] - subset["predicted_change_m"]),
            "mae_persistence_m": mae(subset["actual_change_m"]),
        },
    }


def grid(config: dict) -> list[dict]:
    keys = ["feature_set", "max_depth", "n_estimators", "learning_rate"]
    return [dict(zip(keys, values)) for values in
            itertools.product(*(config["grid"][k] for k in keys))]


def _simplicity(params: dict):
    return (0 if params["feature_set"] == "core" else 1, params["max_depth"],
            params["n_estimators"], params["learning_rate"])


def select_configuration(development_series: pd.Series, config: dict):
    """Choose the lowest development MAE on cutoffs every candidate could score.

    Ties go to the simpler candidate. Returns ``(selection, results_by_candidate)``.
    The series passed in must end by the development period's last target day.
    """
    end = pd.Timestamp(PERIODS["development"][1])
    if len(development_series) and development_series.index.max() > end:
        raise PeriodError("selection received data after the development period")
    candidates = grid(config)
    results = [run_period(development_series, "development", p, config) for p in candidates]
    common = set(scored(results[0])["cutoff"])
    for table in results[1:]:
        common &= set(scored(table)["cutoff"])
    if not common:
        raise ValueError("no development cutoff can be scored by every candidate")
    summary = []
    for params, table in zip(candidates, results):
        data = table[table["cutoff"].isin(common)]
        error = (data["actual_change_m"] - data["predicted_change_m"]).abs()
        summary.append({"params": params, "mae_common_m": float(error.mean()),
                        "mae_all_scored_m": error_metrics(table)["mae_xgb_m"],
                        "scored_cutoffs": len(scored(table))})
    best = min(summary, key=lambda s: (round(s["mae_common_m"], 6), _simplicity(s["params"])))
    common_rows = results[0][results[0]["cutoff"].isin(common)]
    selection = {
        "chosen": best["params"],
        "chosen_mae_common_m": best["mae_common_m"],
        "persistence_mae_common_m": float(common_rows["actual_change_m"].abs().mean()),
        "common_cutoffs": len(common),
        "first_common_cutoff": str(min(common).date()),
        "last_common_cutoff": str(max(common).date()),
        "best_by_feature_set": {
            name: min((s for s in summary if s["params"]["feature_set"] == name),
                      key=lambda s: s["mae_common_m"])
            for name in config["grid"]["feature_set"]},
        "candidates": summary,
    }
    return selection, results


def block_bootstrap_ratio(results: pd.DataFrame, config: dict) -> list[float] | None:
    """Percentile interval of MAE_xgb / MAE_persistence from 14-day moving blocks."""
    data = scored(results).sort_values("cutoff")
    settings = config["bootstrap"]
    if len(data) < 2:
        return None
    cutoffs = data["cutoff"].to_numpy()
    xgb = (data["actual_change_m"] - data["predicted_change_m"]).abs().to_numpy()
    base = data["actual_change_m"].abs().to_numpy()
    span = np.timedelta64(settings["block_days"], "D")
    ends = np.searchsorted(cutoffs, cutoffs + span, side="left")
    blocks = [np.arange(i, ends[i]) for i in range(len(cutoffs))]
    generator = np.random.default_rng(config["seed"])
    ratios = []
    for _ in range(settings["replicates"]):
        chosen, size = [], 0
        while size < len(cutoffs):
            block = blocks[generator.integers(len(blocks))]
            chosen.append(block)
            size += len(block)
        index = np.concatenate(chosen)[:len(cutoffs)]
        denominator = base[index].sum()
        if denominator > 0:
            ratios.append(xgb[index].sum() / denominator)
    if not ratios:
        return None
    tail = (1 - settings["level"]) / 2
    return [float(q) for q in np.quantile(ratios, [tail, 1 - tail])]


def release_gate(results: pd.DataFrame, config: dict) -> dict:
    """The release decision, from evaluation results only."""
    require_period(results, "evaluation")
    rules = config["gate"]
    metrics = error_metrics(results)
    persistence, windows = metrics["mae_persistence_m"], metrics["non_overlapping_windows"]
    ratio = metrics["ratio"]
    flat = persistence is not None and persistence < rules["near_zero_persistence_m"]
    if persistence is None:
        outcome, reason = "training_unavailable", "No evaluation cutoff could be scored"
    elif flat:
        outcome, reason = "failed", "Persistence error near zero; skill undefined (review)"
        ratio = None
    elif windows < rules["min_nonoverlap_windows"]:
        outcome = "failed"
        reason = (f"Only {windows} non-overlapping windows "
                  f"(minimum {rules['min_nonoverlap_windows']})")
    elif ratio > rules["max_ratio"]:
        outcome = "failed"
        reason = (f"Did not beat persistence by the required margin "
                  f"(ratio {ratio:.3f}, gate {rules['max_ratio']})")
    else:
        outcome = "passed"
        reason = f"Ratio {ratio:.3f} on {windows} non-overlapping windows"
    return {
        "outcome": outcome, "reason": reason, "flag_for_review": bool(flat),
        "ratio": ratio, "skill": None if ratio is None else 1 - ratio,
        "ratio_interval": None if ratio is None else block_bootstrap_ratio(results, config),
        "metrics": metrics,
    }
