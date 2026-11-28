"""M1B-R2: predict the departure from the usual seasonal change. Development only.

    cd ml
    .venv\\Scripts\\python -m research.residual --data D:\\Projects\\HydroPulse-Data

The baseline of every row uses only years before that row's issue day. The model
is fitted only on rows whose target day is on or before the refit cutoff.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost

from hydropulse_ml import config as paths
from hydropulse_ml.model import canonical_json
from hydropulse_ml.watch import reference_changes

from . import data, forecasts, metrics
from .run import BACHUPALLY, rain_files, station_rain, without_nan

HERE = Path(__file__).resolve().parent
MODEL = "xgb_abs_residual"
COMPARED = ("persistence", "last_year", "climatology", "xgb_abs_level", "xgb_abs_rain", MODEL)
MINIMUM_REFERENCE = 10


def seasonal_baseline(series: pd.Series, t0, horizon: int = 14) -> float:
    """Median prior-year change around ``t0 + horizon``, or NaN with too few values."""
    changes, _ = reference_changes(series, t0, pd.Timestamp(t0) + pd.Timedelta(days=horizon),
                                   horizon)
    return float(np.median(changes)) if len(changes) >= MINIMUM_REFERENCE else np.nan


def add_baseline(table: pd.DataFrame, daily: dict, horizon: int = 14) -> pd.DataFrame:
    return table.assign(baseline=[seasonal_baseline(daily[s], d, horizon)
                                  for s, d in zip(table["station_id"], table["day"])])


def backtest(table: pd.DataFrame, wanted: pd.DataFrame, features: list, config: dict) -> tuple:
    """Predictions for the ``wanted`` rows, refit on the base protocol's schedule."""
    fence = pd.Timestamp(config["development_fence"])
    horizon = pd.Timedelta(days=config["horizon_days"])
    cutoffs = pd.date_range(config["first_cutoff"], fence - horizon, freq="W-MON")
    usable = table.dropna(subset=features + ["target", "baseline"])
    parts, fits, step = [], [], config["refit_every_cutoffs"]
    for start in range(0, len(cutoffs), step):
        block = cutoffs[start:start + step]
        train = usable[usable["target_day"] <= block[0]]
        test = wanted[wanted["day"].isin(block)].dropna(subset=features + ["baseline"])
        if len(train) < config["min_training_rows"] or not len(test):
            continue
        assert train["target_day"].max() <= block[0]
        params = dict(config["xgb_fixed"], seed=config["seed"], **config["xgb_absolute"])
        rounds = params.pop("n_estimators")
        matrix = xgboost.DMatrix(train[features].to_numpy(float),
                                 label=(train["target"] - train["baseline"]).to_numpy(),
                                 feature_names=features)
        booster = xgboost.train(params, matrix, num_boost_round=rounds)
        departure = booster.predict(xgboost.DMatrix(test[features].to_numpy(float),
                                                    feature_names=features))
        part = test[["station_id", "day", "baseline"]].copy()
        part[MODEL] = test["baseline"].to_numpy() + departure.astype(float)
        parts.append(part)
        fits.append({"cutoff": str(block[0].date()), "training_rows": len(train),
                     "last_training_target": str(train["target_day"].max().date())})
    return pd.concat(parts, ignore_index=True), fits


def comparison(rows: pd.DataFrame, config: dict, minimum: int) -> dict:
    """All methods against each reference on the same rows."""
    count = rows.groupby("station_id").size()
    rows = rows[rows["station_id"].isin(count[count >= minimum].index)]
    out = {"station_cutoffs": len(rows), "stations": int(rows["station_id"].nunique())}
    if not len(rows):
        return out
    decline = (rows["actual"] >= rows["decline_threshold"]) & (rows["actual"] >= 0.10)
    monsoon = rows["cutoff"].dt.month.isin(config["monsoon_months"])
    out["decline_cutoffs"] = int(decline.sum())
    for method in COMPARED:
        error = (rows["actual"] - rows[method]).abs()
        entry = {"mae_m": float(error.mean())}
        for reference in ("persistence", "climatology"):
            base = (rows["actual"] - rows[reference]).abs()
            if method == reference or base.sum() == 0:
                continue
            pooled, low, high = metrics.pooled_ratio_interval(rows, method, reference, config)
            per = metrics.station_ratios(rows, method, 1, reference)
            entry[f"vs_{reference}"] = {
                "pooled_ratio": pooled, "lo": low, "hi": high,
                "median_station_ratio": float(per.median()),
                "share_stations_at_most_0_95": float((per <= 0.95).mean()),
                "share_stations_better": float((per < 1).mean()),
                "p90_station_ratio": float(per.quantile(0.9))}
            for name, mask in (("monsoon", monsoon), ("rest", ~monsoon), ("declines", decline)):
                total = base[mask].sum()
                entry[f"vs_{reference}"][name] = (
                    float(error[mask].sum() / total) if total else None)
        out[method] = entry
    return out


def decide(result: dict, rule: dict) -> dict:
    against = result[MODEL]["vs_climatology"]
    need = rule["meaningful_improvement_requires_all"]
    checks = {
        "pooled": against["pooled_ratio"] <= need["pooled_ratio_to_seasonal_at_most"],
        "interval": against["hi"] < need["pooled_ratio_interval_upper_below"],
        "median_station": (against["median_station_ratio"]
                           <= need["median_station_ratio_to_seasonal_at_most"])}
    met = all(checks.values())
    return {"checks": {k: bool(v) for k, v in checks.items()},
            "meaningful_improvement": bool(met),
            "action": None if met else rule["if_not_met"]}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=paths.ARTIFACTS_ROOT / "m1br" / "res-1")
    args = parser.parse_args(argv)
    output = args.output.resolve()
    if paths.ARTIFACTS_ROOT / "m1br" not in output.parents:
        raise SystemExit("output must be under ml/artifacts/m1br/")
    own = json.loads((HERE / "residual_protocol.json").read_text(encoding="utf-8"))
    config = json.loads((HERE / own["base_protocol"]).read_text(encoding="utf-8"))
    assert own["development_fence"] == config["development_fence"]
    base_dir = paths.ARTIFACTS_ROOT / "m1br" / own["base_predictions_run"]
    previous = pd.read_csv(base_dir / "development_predictions.csv",
                           parse_dates=["cutoff", "target_day"])
    if previous["target_day"].max() > pd.Timestamp(config["development_fence"]):
        raise data.FenceError("saved predictions extend past the fence")
    output.mkdir(parents=True, exist_ok=False)

    daily_file = paths.ARTIFACTS_ROOT / "daily" / "daily_levels.csv"
    meta = data.stations(paths.ARTIFACTS_ROOT / "identity" / "stations.csv")
    daily = data.load_daily(daily_file, config["development_fence"])
    eligible = pd.read_csv(base_dir / "eligibility.csv")
    pool = list(eligible.loc[eligible["pool"], "station_id"])
    files, _ = rain_files(args.data, range(2021, 2025))
    rain_by_station, _ = station_rain(meta, pool + [BACHUPALLY], files,
                                      pd.Timestamp(config["development_fence"]))
    everything = forecasts.build_table(daily, rain_by_station, config)
    everything = add_baseline(everything, daily, config["horizon_days"])
    training = everything[everything["station_id"].isin(pool)]

    keys = previous[["station_id", "cutoff"]].rename(columns={"cutoff": "day"})
    mondays = everything[(everything["day"].dt.weekday == 0)
                         & (everything["station_id"] == BACHUPALLY)][["station_id", "day"]]
    wanted = everything.merge(pd.concat([keys, mondays]), on=["station_id", "day"])
    predictions, fits = backtest(training, wanted, own["features"], config)

    merged = previous.merge(predictions.rename(columns={"day": "cutoff"}),
                            on=["station_id", "cutoff"], how="left")
    both = merged.dropna(subset=["baseline", "climatology"])
    gap = float((both["baseline"] - both["climatology"]).abs().max())
    if gap > 1e-4 or (merged["baseline"].notna() != merged["climatology"].notna()).any():
        raise RuntimeError(f"baseline differs from the benchmark of the base run ({gap})")
    merged.to_csv(output / "development_predictions.csv", index=False, lineterminator="\n",
                  float_format="%.5f")

    primary = merged.dropna(subset=list(COMPARED))
    minimum = config["min_station_cutoffs"]
    result = comparison(primary, config, minimum)
    count = primary.groupby("station_id").size()
    primary = primary[primary["station_id"].isin(count[count >= minimum].index)]
    flat = set(eligible.loc[eligible["densest_band_share"] >= 0.2, "station_id"])
    pilot = set(eligible.loc[eligible["pilot_district"], "station_id"])
    subsets = {
        "2023": comparison(primary[primary["cutoff"].dt.year == 2023], config, 1),
        "2024": comparison(primary[primary["cutoff"].dt.year == 2024], config, 1),
        "flat_band_stations": comparison(primary[primary["station_id"].isin(flat)], config, 1),
        "pilot_district": comparison(primary[primary["station_id"].isin(pilot)], config, 1),
    }
    # Bachupally: outside the pool, so no direct model exists for it.
    own_rows = wanted[wanted["station_id"] == BACHUPALLY].merge(
        predictions[["station_id", "day", MODEL]], on=["station_id", "day"])
    own_rows = own_rows.dropna(subset=["target", "baseline", MODEL])
    bachupally = None
    if len(own_rows):
        absolute = lambda name: (own_rows["target"] - own_rows[name]).abs().sum()  # noqa: E731
        bachupally = {
            "cutoffs": len(own_rows),
            "model_vs_seasonal": float(absolute(MODEL) / absolute("baseline")),
            "model_vs_persistence": float(absolute(MODEL) / own_rows["target"].abs().sum()),
            "seasonal_vs_persistence": float(absolute("baseline")
                                             / own_rows["target"].abs().sum())}
    report = without_nan({
        "protocol": own, "label": "development only (data to 2024-12-31); retrospective",
        "files": {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest()
                  for n in ("residual_protocol.json", "residual.py", "protocol.json")},
        "table_rows": len(training), "rows_with_baseline": int(training["baseline"].notna().sum()),
        "fits": len(fits), "first_fit": fits[0], "last_fit": fits[-1],
        "scored_rows_in_base_run": len(previous),
        "rows_with_new_prediction": int(merged[MODEL].notna().sum()),
        "primary": result, "subsets": subsets, "bachupally_diagnostic": bachupally,
        "decision": decide(result, own["decision_rule"])})
    canonical_json(report)
    (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                        encoding="utf-8", newline="\n")
    json.dump({"primary": result, "decision": report["decision"],
               "bachupally": bachupally}, sys.stdout, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
