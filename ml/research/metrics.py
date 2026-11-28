"""Development metrics, joint time-block resampling and gate operating characteristics."""

import numpy as np
import pandas as pd

BENCHMARKS = ("persistence", "damped_trend", "climatology", "last_year")
FITTED = tuple(f"{model}_{kind}" for model in ("ridge", "xgb", "xgb_abs")
               for kind in ("level", "rain", "oracle"))


def absolute_errors(results: pd.DataFrame, methods) -> pd.DataFrame:
    return pd.DataFrame({m: (results["actual"] - results[m]).abs() for m in methods},
                        index=results.index)


def station_ratios(results: pd.DataFrame, method: str, minimum: int,
                   reference: str = "persistence") -> pd.Series:
    """MAE ratio per station on cutoffs where both methods have a prediction."""
    pair = results.dropna(subset=[method, reference])
    errors = absolute_errors(pair, [method, reference])
    grouped = errors.groupby(pair["station_id"])
    count, mean = grouped.size(), grouped.mean()
    keep = (count >= minimum) & (mean[reference] >= 0.01)
    return (mean[method] / mean[reference])[keep]


def block_weights(cutoffs: pd.Series, block: int, replicates: int, seed: int):
    """Joint resampling of calendar blocks of cutoffs: every station gets the same draw."""
    unique = np.sort(cutoffs.unique())
    ids = np.arange(len(unique)) // block
    n_blocks = ids.max() + 1
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, n_blocks, size=(replicates, n_blocks))
    weights = np.stack([np.bincount(d, minlength=n_blocks) for d in draws])
    position = pd.Series(ids, index=unique).reindex(cutoffs).to_numpy()
    return weights, position, n_blocks


def pooled_ratio_interval(results: pd.DataFrame, method: str, reference: str, config: dict):
    """Pooled MAE ratio with a time-block bootstrap interval (blocks shared by stations)."""
    pair = results.dropna(subset=[method, reference])
    errors = absolute_errors(pair, [method, reference])
    b = config["bootstrap"]
    weights, position, n_blocks = block_weights(pair["cutoff"], b["block_cutoffs"],
                                                b["replicates"], config["seed"])
    top = np.bincount(position, errors[method], minlength=n_blocks)
    bottom = np.bincount(position, errors[reference], minlength=n_blocks)
    sample = (weights @ top) / (weights @ bottom)
    tail = (1 - b["level"]) / 2
    return (float(errors[method].sum() / errors[reference].sum()),
            float(np.quantile(sample, tail)), float(np.quantile(sample, 1 - tail)))


def summarise(results: pd.DataFrame, config: dict) -> pd.DataFrame:
    rows = []
    minimum = config["min_station_cutoffs"]
    for method in BENCHMARKS[1:] + FITTED:
        ratios = station_ratios(results, method, minimum)
        pooled, low, high = pooled_ratio_interval(results, method, "persistence", config)
        pair = results.dropna(subset=[method])
        monsoon = pair["cutoff"].dt.month.isin(config["monsoon_months"])
        decline = ((pair["actual"] >= pair["decline_threshold"]) & (pair["actual"] >= 0.10))

        def ratio(mask):
            part = pair[mask]
            base = part["actual"].abs().sum()
            return float((part["actual"] - part[method]).abs().sum() / base) if base else np.nan

        rows.append({
            "method": method, "station_cutoffs": len(pair), "stations": len(ratios),
            "median_station_ratio": float(ratios.median()),
            "p25": float(ratios.quantile(0.25)), "p75": float(ratios.quantile(0.75)),
            "share_stations_at_most_0_95": float((ratios <= 0.95).mean()),
            "pooled_ratio": pooled, "pooled_lo": low, "pooled_hi": high,
            "monsoon_ratio": ratio(monsoon), "dry_ratio": ratio(~monsoon),
            "decline_ratio": ratio(decline), "decline_cutoffs": int(decline.sum()),
        })
    return pd.DataFrame(rows)


def gate_probability(results: pd.DataFrame, method: str, true_ratio: float, stations: list,
                     evaluation_cutoffs: int = 44, block: int = 4, replicates: int = 2000,
                     inner: int = 0, seed: int = 42, threshold: float = 0.95) -> dict:
    """How often a model of known true skill passes the gate, from real error series.

    Each station's model errors are rescaled so its ratio to persistence equals
    ``true_ratio``; the paired error series are then resampled in calendar blocks
    shared by all stations, to the length of an evaluation period.
    ``inner`` > 0 also applies "interval upper bound below 1" by resampling
    inside each replicate.
    """
    data = results[results["station_id"].isin(stations)].dropna(subset=[method, "persistence"])
    errors = absolute_errors(data, [method, "persistence"])
    unique = np.sort(data["cutoff"].unique())
    ids = pd.Series(np.arange(len(unique)) // block, index=unique)
    n_blocks = int(ids.max()) + 1
    position = ids.reindex(data["cutoff"]).to_numpy()
    names = sorted(data["station_id"].unique())
    column = pd.Series(range(len(names)), index=names).reindex(data["station_id"]).to_numpy()
    top = np.zeros((n_blocks, len(names)))
    bottom = np.zeros_like(top)
    np.add.at(top, (position, column), errors[method].to_numpy())
    np.add.at(bottom, (position, column), errors["persistence"].to_numpy())
    scale = true_ratio * bottom.sum(axis=0) / top.sum(axis=0)
    top = top * scale
    take = max(1, round(evaluation_cutoffs / block))
    rng = np.random.default_rng(seed)
    passed = np.zeros((replicates, len(names)), dtype=bool)
    strict = np.zeros_like(passed)
    medians = np.zeros(replicates)
    for r in range(replicates):
        draw = rng.integers(0, n_blocks, take)
        t, b = top[draw], bottom[draw]
        with np.errstate(invalid="ignore", divide="ignore"):
            ratio = t.sum(axis=0) / b.sum(axis=0)
        passed[r] = ratio <= threshold
        medians[r] = np.nanmedian(ratio)
        if inner:
            pick = rng.integers(0, take, (inner, take))
            top_sum, bottom_sum = t[pick].sum(axis=1), b[pick].sum(axis=1)
            # A station with no data in a resample counts as not passing.
            resampled = np.where(bottom_sum > 0,
                                 top_sum / np.where(bottom_sum > 0, bottom_sum, 1), np.inf)
            upper = np.quantile(resampled, 0.95, axis=0, method="higher")
            strict[r] = passed[r] & (upper < 1.0)
    out = {"true_ratio": true_ratio, "stations": len(names), "blocks_per_evaluation": take,
           "per_station_pass": float(passed.mean()),
           "any_station_passes": float(passed.any(axis=1).mean()),
           "median_station_ratio_passes": float((medians <= threshold).mean())}
    if inner:
        out["per_station_pass_with_interval"] = float(strict.mean())
        out["any_station_passes_with_interval"] = float(strict.any(axis=1).mean())
    return out
