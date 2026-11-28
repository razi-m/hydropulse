"""Run the M1B-R development study. Local only; development data only.

    cd ml
    .venv\\Scripts\\python -m research.run --data D:\\Projects\\HydroPulse-Data
"""

import argparse
import json
import platform
import sys
from pathlib import Path

import numpy
import pandas as pd
import sklearn
import xgboost

from hydropulse_ml import config as paths
from hydropulse_ml.model import canonical_json

from . import data, forecasts, metrics, rain

HERE = Path(__file__).resolve().parent
BACHUPALLY = "st_9635c3144c9d"


def without_nan(value):
    """Undefined numbers become null in the report."""
    if isinstance(value, dict):
        return {key: without_nan(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [without_nan(item) for item in value]
    if isinstance(value, float) and not numpy.isfinite(value):
        return None
    return value


def rain_files(root: Path, years) -> tuple[dict, list]:
    files, used = {}, []
    for year in years:
        found = sorted((root / "rainfall" / f"imd-rf25-{year}").glob("*.grd"))
        if not found:
            raise FileNotFoundError(f"no IMD grid for {year}")
        manifest = json.loads((found[-1].parent / (found[-1].name + ".manifest.json"))
                              .read_text(encoding="utf-8"))
        files[year] = found[-1]
        used.append({"file": found[-1].name, "sha256": manifest["sha256"]})
    return files, used


def station_rain(meta: pd.DataFrame, stations: list, files: dict, fence) -> tuple[dict, list]:
    cells, skipped = {}, []
    for station in stations:
        row = meta.loc[station]
        try:
            cells[station] = rain.nearest_cell(row["source_latitude"], row["source_longitude"])
        except rain.RainError:
            skipped.append(station)
    series = rain.cell_series(files, set(cells.values()), fence)
    return {s: series[c] for s, c in cells.items()}, skipped


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=paths.ARTIFACTS_ROOT / "m1br" / "dev-1")
    args = parser.parse_args(argv)
    output = args.output.resolve()
    if paths.ARTIFACTS_ROOT / "m1br" not in output.parents:
        raise SystemExit("output must be under ml/artifacts/m1br/")
    output.mkdir(parents=True, exist_ok=False)
    config = json.loads((HERE / "protocol.json").read_text(encoding="utf-8"))
    daily_file = paths.ARTIFACTS_ROOT / "daily" / "daily_levels.csv"
    meta = data.stations(paths.ARTIFACTS_ROOT / "identity" / "stations.csv")

    daily = data.load_daily(daily_file, config["development_fence"])
    eligible = data.eligibility(daily, meta, data.availability(daily_file, 2025),
                                data.availability(daily_file, 2026))
    eligible.to_csv(output / "eligibility.csv", index=False, lineterminator="\n")
    pool = list(eligible.loc[eligible["pool"], "station_id"])

    files, rain_used = rain_files(args.data, range(2021, 2025))
    rain_by_station, skipped = station_rain(meta, pool, files, pd.Timestamp(
        config["development_fence"]))
    table = forecasts.build_table(daily, rain_by_station, config)
    results = forecasts.backtest(table, daily, config)
    results.to_csv(output / "development_predictions.csv", index=False,
                   lineterminator="\n", float_format="%.5f")
    summary = metrics.summarise(results, config)
    summary.to_csv(output / "summary.csv", index=False, lineterminator="\n",
                   float_format="%.4f")

    targets = sorted(eligible.loc[eligible["target_candidate"], "station_id"])
    pilot = set(eligible.loc[eligible["pilot_district"], "station_id"])
    subsets = {}
    for name, ids in (("pilot_district_pool", pilot), ("target_candidates", set(targets)),
                      ("bachupally", {BACHUPALLY})):
        part = results[results["station_id"].isin(ids)]
        if not len(part):
            continue
        subset_config = dict(config, min_station_cutoffs=1) if name == "bachupally" else config
        subsets[name] = metrics.summarise(part, subset_config).to_dict("records")

    increments = {}
    for model in ("ridge", "xgb", "xgb_abs"):
        for kind in ("rain", "oracle"):
            ratio, low, high = metrics.pooled_ratio_interval(
                results, f"{model}_{kind}", f"{model}_level", config)
            per = metrics.station_ratios(results, f"{model}_{kind}",
                                         config["min_station_cutoffs"], f"{model}_level")
            increments[f"{model}_{kind}_vs_level"] = {
                "pooled_ratio": ratio, "lo": low, "hi": high,
                "median_station_ratio": float(per.median()),
                "share_stations_improved": float((per < 1).mean())}

    # Stop rules, applied mechanically.
    rules = config["stop_rules"]
    medians = summary.set_index("method")["median_station_ratio"]
    oracle = float(min(medians[m] for m in medians.index if m.endswith("_oracle")))
    best_benchmark = float(min([1.0] + [medians[m] for m in metrics.BENCHMARKS[1:]]))
    candidates = {m: float(medians[m]) for m in medians.index if m.endswith("_rain")}
    best = min(candidates, key=candidates.get)
    decision = {
        "best_oracle_median_station_ratio": oracle,
        "oracle_rule_met": oracle <= rules["oracle_rain_median_station_ratio_at_most"],
        "best_benchmark_median_station_ratio": best_benchmark,
        "best_past_rain_method": best,
        "best_past_rain_median_station_ratio": candidates[best],
        "candidate_rule_met": bool(
            candidates[best] <= rules["candidate_median_station_ratio_at_most"]
            and candidates[best] < best_benchmark),
    }

    scored = results.groupby("station_id").size()
    stations = sorted(scored[scored >= config["min_station_cutoffs"]].index)
    chosen = stations if not targets else [s for s in stations if s in set(targets)]
    operating = []
    for ratio in (1.0, 0.95, 0.9, 0.85, 0.8):
        operating.append(metrics.gate_probability(
            results, best, ratio, stations, inner=200, replicates=1000,
            seed=config["seed"]))
    sensitivity = [metrics.gate_probability(results, best, 1.0, stations, block=b,
                                            seed=config["seed"]) for b in (2, 8)]
    family = metrics.gate_probability(results, best, 1.0, chosen, inner=200,
                                      replicates=1000, seed=config["seed"]) if chosen else None

    report = {
        "protocol": config, "label": "development only (data to 2024-12-31); retrospective",
        "environment": {"python": platform.python_version(), "xgboost": xgboost.__version__,
                        "numpy": numpy.__version__, "pandas": pd.__version__,
                        "scikit-learn": sklearn.__version__},
        "rain_inputs": rain_used,
        "eligibility": {"stations": len(eligible), "pool": len(pool),
                        "pool_in_pilot_districts": len(pilot & set(pool)),
                        "target_candidates": targets, "outside_rain_grid": skipped},
        "table_rows": len(table),
        "scored": {"station_cutoffs": len(results),
                   "stations": int(results["station_id"].nunique()),
                   "first_cutoff": str(results["cutoff"].min().date()),
                   "last_cutoff": str(results["cutoff"].max().date()),
                   "stations_with_enough_cutoffs": len(stations)},
        "subsets": subsets, "rain_increment": increments, "decision": decision,
        "gate_operating_characteristics": {"method": best, "block4": operating,
                                           "block_sensitivity_null": sensitivity,
                                           "target_family_null": family},
    }
    report = without_nan(report)
    canonical_json(report)  # refuses anything that is still not valid JSON
    text = json.dumps(report, indent=2, sort_keys=True)
    (output / "report.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    pd.set_option("display.width", 250)
    print(summary.round(3).to_string(index=False))
    json.dump({"decision": decision, "scored": report["scored"],
               "eligibility": report["eligibility"]}, sys.stdout, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
