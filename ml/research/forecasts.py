"""Pooled rolling-origin development backtest of benchmarks and simple challengers.

Every fitted model is trained only on rows, from all stations, whose target day
is on or before the refit cutoff. All fitted methods are compared on identical
station-cutoffs. Positive change means the water level fell.
"""

import numpy as np
import pandas as pd
import xgboost
from sklearn.linear_model import Ridge

from hydropulse_ml.benchmarks import same_period_last_year
from hydropulse_ml.watch import reference_changes

from . import rain as rain_module
from .data import FenceError

KINDS = ("level", "rain", "oracle")


def station_rows(series: pd.Series, rain: pd.Series, horizon: int = 14) -> pd.DataFrame:
    """One row per day with a level: features known at that day, and the later change."""
    frame = pd.DataFrame(index=series.index)
    for k in (1, 3, 7, 14):
        frame[f"d{k}"] = series - series.shift(k)
    angle = 2 * np.pi * series.index.day_of_year / 365.25
    frame["doy_sin"], frame["doy_cos"] = np.sin(angle), np.cos(angle)
    past = rain_module.past_features(rain).reindex(series.index)
    frame = frame.join(past)
    frame["rain_anom_90"] = rain_module.seasonal_anomaly(rain).reindex(series.index)
    frame = frame.join(rain_module.oracle_features(rain).reindex(series.index))
    frame["target"] = series.shift(-horizon) - series
    frame["target_day"] = frame.index + pd.Timedelta(days=horizon)
    return frame[series.notna()]


def build_table(daily: dict, rain_by_station: dict, config: dict) -> pd.DataFrame:
    fence = pd.Timestamp(config["development_fence"])
    needed = config["level_features"] + config["rain_features"] + config["oracle_features"]
    parts = []
    for station in sorted(rain_by_station):
        series = daily[station]
        if series.index.max() > fence or rain_by_station[station].index.max() > fence:
            raise FenceError(f"{station}: data after {fence.date()}")
        rows = station_rows(series, rain_by_station[station], config["horizon_days"])
        rows = rows.dropna(subset=needed + ["target"])
        rows.insert(0, "station_id", station)
        parts.append(rows.rename_axis("day").reset_index())
    table = pd.concat(parts, ignore_index=True)
    return table.sort_values(["day", "station_id"], kind="mergesort").reset_index(drop=True)


def feature_list(kind: str, config: dict) -> list:
    out = list(config["level_features"])
    if kind in ("rain", "oracle"):
        out += config["rain_features"]
    if kind == "oracle":
        out += config["oracle_features"]
    return out


def fit_predict(train: pd.DataFrame, test: pd.DataFrame, config: dict) -> dict:
    """``{method: predictions}`` for ``test`` from models fitted on ``train``."""
    y = train["target"].to_numpy()
    momentum = train["d14"].to_numpy()
    denom = float(momentum @ momentum)
    k = float(momentum @ y) / denom if denom else 0.0
    out = {"damped_trend": k * test["d14"].to_numpy()}
    for kind in KINDS:
        columns = feature_list(kind, config)
        x, x_new = train[columns].to_numpy(float), test[columns].to_numpy(float)
        mean, scale = x.mean(axis=0), x.std(axis=0)
        scale[scale == 0] = 1.0
        ridge = Ridge(alpha=config["ridge_alpha"]).fit((x - mean) / scale, y)
        out[f"ridge_{kind}"] = ridge.predict((x_new - mean) / scale)
        matrix = xgboost.DMatrix(x, label=y, feature_names=columns)
        matrix_new = xgboost.DMatrix(x_new, feature_names=columns)
        for suffix, key in (("", "xgb_squared"), ("_abs", "xgb_absolute")):
            params = dict(config["xgb_fixed"], seed=config["seed"], **config[key])
            rounds = params.pop("n_estimators")
            booster = xgboost.train(params, matrix, num_boost_round=rounds)
            out[f"xgb{suffix}_{kind}"] = booster.predict(matrix_new).astype(float)
    return out


def backtest(table: pd.DataFrame, daily: dict, config: dict) -> pd.DataFrame:
    """One row per scored station-cutoff, with every method's predicted change."""
    horizon = pd.Timedelta(days=config["horizon_days"])
    fence = pd.Timestamp(config["development_fence"])
    cutoffs = pd.date_range(config["first_cutoff"], fence - horizon, freq="W-MON")
    results, step = [], config["refit_every_cutoffs"]
    for start in range(0, len(cutoffs), step):
        block = cutoffs[start:start + step]
        train = table[table["target_day"] <= block[0]]
        test = table[table["day"].isin(block)]
        if len(train) < config["min_training_rows"] or not len(test):
            continue
        predictions = fit_predict(train, test, config)
        part = test[["station_id", "day", "target_day", "target"]].copy()
        part["training_rows"] = len(train)
        part["last_training_target_day"] = train["target_day"].max()
        for name, values in predictions.items():
            part[name] = values
        results.append(part)
    out = pd.concat(results, ignore_index=True).rename(
        columns={"day": "cutoff", "target": "actual"})
    out["persistence"] = 0.0
    climatology, last_year, threshold = [], [], []
    for row in out.itertuples():
        series = daily[row.station_id]
        changes, _ = reference_changes(series, row.cutoff, row.target_day,
                                       config["horizon_days"])
        climatology.append(float(np.median(changes)) if len(changes) >= 10 else np.nan)
        value = same_period_last_year(series, row.cutoff)
        last_year.append(np.nan if value is None else value)
        past = series.loc[:row.cutoff]
        earlier = (past - past.shift(config["horizon_days"])).dropna()
        threshold.append(float(earlier.quantile(config["decline_quantile"]))
                         if len(earlier) >= 100 else np.nan)
    out["climatology"], out["last_year"] = climatology, last_year
    out["decline_threshold"] = threshold
    return out
