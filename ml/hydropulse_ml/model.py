"""XGBoost regression of the 14-day change, and model identity (Schema section 3.9)."""

import hashlib
import json

import numpy as np
import pandas as pd
import xgboost

from .features import TARGET, feature_names


def booster_params(params: dict, fixed: dict, seed: int) -> dict:
    return {**fixed, "max_depth": params["max_depth"],
            "learning_rate": params["learning_rate"], "seed": seed}


def train(rows: pd.DataFrame, params: dict, fixed: dict, seed: int) -> xgboost.Booster:
    names = feature_names(params["feature_set"])
    matrix = xgboost.DMatrix(rows[names].to_numpy(dtype="float64"),
                             label=rows[TARGET].to_numpy(dtype="float64"), feature_names=names)
    return xgboost.train(booster_params(params, fixed, seed), matrix,
                         num_boost_round=params["n_estimators"])


def predict(booster: xgboost.Booster, row: pd.DataFrame, feature_set: str) -> float:
    names = feature_names(feature_set)
    matrix = xgboost.DMatrix(row[names].to_numpy(dtype="float64"), feature_names=names)
    return float(np.asarray(booster.predict(matrix))[0])


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False)


def training_subset_fingerprint(rows_by_station: dict[str, pd.DataFrame]) -> str:
    """Station ids, row counts and first and last target day of the training rows."""
    subset = []
    for station in sorted(rows_by_station):
        index = rows_by_station[station].index
        target = index + pd.Timedelta(days=14)
        subset.append({"station_id": station, "rows": len(index),
                       "first_target_day": str(target.min().date()),
                       "last_target_day": str(target.max().date())})
    return hashlib.sha256(canonical_json(subset).encode("utf-8")).hexdigest()


def model_version_id(*, scope: str, station_id: str | None, training_subset_fingerprint: str,
                     source_md5s: list[str], cleaning_config_version: str,
                     feature_config_version: str, model_config_version: str, params: dict,
                     seed: int, training_cutoff: str, code_version: str) -> str:
    if (scope == "single_station") != (station_id is not None):
        raise ValueError("station_id is required exactly for single_station models")
    identity = {
        "scope": scope, "station_id": station_id,
        "training_subset_fingerprint": training_subset_fingerprint,
        "source_md5s": sorted(source_md5s),
        "cleaning_config_version": cleaning_config_version,
        "feature_config_version": feature_config_version,
        "model_config_version": model_config_version, "params": params, "seed": seed,
        "training_cutoff": training_cutoff, "code_version": code_version,
    }
    return "mv_" + hashlib.sha256(canonical_json(identity).encode("utf-8")).hexdigest()[:24]
